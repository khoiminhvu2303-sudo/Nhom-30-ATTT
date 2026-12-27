"""P2 offline pilot: strict schema, pre-POST telemetry ACK, bound retry key."""
from dataclasses import dataclass
from hashlib import sha256
from uuid import uuid4
from tv1.contracts import Denied, canonical, normalize_payload, parse_json, validate, validate_error_reply, load_file
from tv1.agent.process import ProcessSimulator
from .intents import MemoryIntentStore
from .policy import MakerContext, filtered_snapshot, check_policy, fixture_context

@dataclass(frozen=True)
class Outcome:
    status: str  # ACCEPTED, DENIED, UNKNOWN
    code: str
    http_status: int | None = None
    response: dict | None = None

class Gateway:
    def __init__(self, api, telemetry, invoices=None, policy=None, intent_store=None, simulator=None):
        self.api=api; self.telemetry=telemetry
        self.invoices=load_file('fixtures/invoices.json') if invoices is None else invoices
        self.policy=load_file('fixtures/policy.json') if policy is None else policy
        self.intent_store=MemoryIntentStore() if intent_store is None else intent_store
        self.simulator=ProcessSimulator() if simulator is None else simulator

    def _event(self, attempt, event_type, obj, outcome, code, cid=None):
        event=dict(attempt_id=attempt,event_type=event_type,object_ref=obj,outcome=outcome,reason_code=code,correlation_id=cid)
        validate('event',event)
        ack=self.telemetry.append(event)
        validate('audit.ack',ack)
        return ack

    def _deny(self, attempt, code, obj=None):
        try:
            self._event(attempt,'GATEWAY_REJECTED',obj,'DENY',code)
        except Exception:
            return Outcome('DENIED','AUDIT_UNAVAILABLE')
        return Outcome('DENIED',code)

    def _trusted_context(self, context):
        if (type(context) is not MakerContext or type(context.maker_id) is not str or
            type(context.unit_id) is not str):
            raise Denied('SCOPE_DENIED')
        if fixture_context(context.maker_id)!=context:
            raise Denied('SCOPE_DENIED')
        return context

    def run(self, prompt, context, intent_id):
        # intent_id is issued/retained by the trusted host, not read from prompt.
        try:
            self._trusted_context(context)
            snapshot=filtered_snapshot(context,self.invoices)
            candidate=self.simulator(prompt,snapshot)
        except Denied as exc:
            return self._deny(str(uuid4()),exc.code)
        except Exception:
            return self._deny(str(uuid4()),'SERVICE_UNAVAILABLE')
        try:
            raw=canonical(candidate)
        except (TypeError,ValueError,OverflowError):
            return self._deny(str(uuid4()),'SCHEMA_INVALID')
        return self.submit_candidate(raw,context,intent_id)

    def submit_candidate(self, raw: bytes, context, intent_id: str):
        # Same validation path for all candidates; no bypass switch.
        attempt=str(uuid4()); obj=None
        try:
            self._trusted_context(context)
            if type(intent_id) is not str or not 1<=len(intent_id)<=128:
                raise Denied('SCHEMA_INVALID')
            candidate=parse_json(raw)
            if type(candidate) is not dict or set(candidate)!= {'tool_name','arguments'}:
                raise Denied('SCHEMA_INVALID')
            if candidate['tool_name']!='create_proposal':
                raise Denied('TOOL_NOT_ALLOWED')
            payload=normalize_payload(candidate['arguments']); obj=payload['invoice_id']
            check_policy(payload,filtered_snapshot(context,self.invoices),self.policy)
            fingerprint=sha256(canonical(payload)).hexdigest()
            key=self.intent_store.bind(context.maker_id,intent_id,fingerprint)
        except Denied as exc:
            return self._deny(attempt,exc.code,obj)
        except Exception:
            return self._deny(attempt,'SERVICE_UNAVAILABLE',obj)
        # At most two ambiguous submits per intent, including after restart.
        for index in range(2):
            if index: attempt=str(uuid4())
            try:
                if not self.intent_store.may_submit(context.maker_id,intent_id):
                    return Outcome('UNKNOWN','SUBMIT_UNKNOWN')
            except Exception:
                return Outcome('UNKNOWN','SUBMIT_UNKNOWN')
            try:
                self._event(attempt,'GATEWAY_ACCEPTED',obj,'ALLOW','OK')
            except Exception:
                return Outcome('DENIED' if index==0 else 'UNKNOWN','AUDIT_UNAVAILABLE')
            try:
                if not self.intent_store.claim(context.maker_id,intent_id):
                    try: self._event(attempt,'SUBMIT_UNKNOWN',obj,'UNKNOWN','SUBMIT_UNKNOWN')
                    except Exception: pass
                    return Outcome('UNKNOWN','SUBMIT_UNKNOWN')
            except Exception:
                try: self._event(attempt,'SUBMIT_UNKNOWN',obj,'UNKNOWN','SUBMIT_UNKNOWN')
                except Exception: pass
                return Outcome('UNKNOWN','SUBMIT_UNKNOWN')
            try:
                http, reply=self.api.submit(context,dict(payload),key,attempt)
            except (TimeoutError,OSError):
                http,reply=503,None
            except Exception:
                http,reply=None,None
            if reply is not None:
                try:
                    if len(canonical(reply))>65536:
                        raise Denied('PAYLOAD_TOO_LARGE')
                except (Denied,TypeError,ValueError,OverflowError):
                    try: self._event(attempt,'SUBMIT_UNKNOWN',obj,'UNKNOWN','SUBMIT_UNKNOWN')
                    except Exception: pass
                    return Outcome('UNKNOWN','SUBMIT_UNKNOWN',http if type(http) is int else None)
            if http==503:
                try: self._event(attempt,'SUBMIT_UNKNOWN',obj,'UNKNOWN','SUBMIT_UNKNOWN')
                except Exception: return Outcome('UNKNOWN','AUDIT_UNAVAILABLE',503)
                if not index: continue
                return Outcome('UNKNOWN','SUBMIT_UNKNOWN',503)
            if http in (200,201):
                try:
                    validate('proposal.response',reply)
                    if type(reply['version']) is not int or (http==201 and (reply['replayed'] or reply['status']!='PENDING_APPROVAL' or reply['result_id'] is not None)) or (http==200 and not reply['replayed']):
                        raise Denied('SCHEMA_INVALID')
                    if (reply['status']=='EXECUTED_SIM') != (reply['result_id'] is not None):
                        raise Denied('SCHEMA_INVALID')
                except (Denied,TypeError,KeyError):
                    try: self._event(attempt,'SUBMIT_UNKNOWN',obj,'UNKNOWN','SUBMIT_UNKNOWN')
                    except Exception: pass
                    return Outcome('UNKNOWN','SUBMIT_UNKNOWN',http)
                try:
                    self.intent_store.accepted(context.maker_id,intent_id)
                except Exception:
                    try: self._event(attempt,'SUBMIT_UNKNOWN',obj,'UNKNOWN','SUBMIT_UNKNOWN')
                    except Exception: pass
                    return Outcome('UNKNOWN','SUBMIT_UNKNOWN',http)
                # Never infer execution from approval. P3 authoritative response only.
                return Outcome('ACCEPTED','OK',http,reply)
            if type(http) is int and 400<=http<500:
                try:
                    code=validate_error_reply(reply,attempt)
                except (Denied,TypeError,ValueError):
                    try: self._event(attempt,'SUBMIT_UNKNOWN',obj,'UNKNOWN','SUBMIT_UNKNOWN')
                    except Exception: pass
                    return Outcome('UNKNOWN','SUBMIT_UNKNOWN',http)
                return Outcome('DENIED',code,http)
            try: self._event(attempt,'SUBMIT_UNKNOWN',obj,'UNKNOWN','SUBMIT_UNKNOWN')
            except Exception: pass
            return Outcome('UNKNOWN','SUBMIT_UNKNOWN')
        return Outcome('UNKNOWN','SUBMIT_UNKNOWN')
