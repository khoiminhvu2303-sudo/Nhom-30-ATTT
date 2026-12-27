"""In-memory test doubles ONLY. No actual payment, IAM, execution or durable audit."""
from copy import deepcopy
from hashlib import sha256
from threading import Lock
from tv1.contracts import canonical, normalize_payload, Denied, validate, load_file
from tv1.gateway.policy import check_policy, filtered_snapshot, fixture_context

class MockAudit:
    def __init__(self): self.events=[]; self.fail=False; self._lock=Lock()
    def append(self,event):
        if self.fail: raise OSError('local mock unavailable')
        validate('event',event)
        with self._lock:
            self.events.append(deepcopy(event)); seq=len(self.events)
        return {'event_id':f'EV-{seq:06}','correlation_id':f'CID-EV-{seq:06}'}

class MockAPI:
    """Independent invocation boundary; shares schema/policy utilities, not production implementation."""
    def __init__(self, invoices=None,policy=None):
        self.invoices=load_file('fixtures/invoices.json') if invoices is None else invoices
        self.policy=load_file('fixtures/policy.json') if policy is None else policy
        self.calls=[]; self.records={}; self.stopped=False; self.lose_next=False; self._lock=Lock()
    def submit(self,context,payload,key,attempt_id):
        def error(status,code): return status,{'error_code':code,'message':'Lab mock','attempt_id':attempt_id,'correlation_id':None}
        with self._lock:
            self.calls.append({'key':key,'attempt_id':attempt_id,'payload':deepcopy(payload)})
            try:
                if fixture_context(context.maker_id)!=context: return error(403,'SCOPE_DENIED')
            except Denied: return error(403,'SCOPE_DENIED')
            if self.stopped: return error(403,'SYSTEM_STOPPED')
            try: payload=normalize_payload(payload)
            except Denied as exc: return error(422,exc.code)
            lookup=(context.maker_id,key); digest=sha256(canonical(payload)).hexdigest()
            if lookup in self.records:
                saved=self.records[lookup]
                if saved[0]!=digest: return error(409,'IDEMPOTENCY_CONFLICT')
                return 200,{**saved[1],'replayed':True}
            try: check_policy(payload,filtered_snapshot(context,self.invoices),self.policy)
            except Denied as exc: return error(403,exc.code)
            i=len(self.records)+1
            reply=dict(proposal_id=f'PR-{i:06}',correlation_id=f'CID-{i:06}',status='PENDING_APPROVAL',version=1,replayed=False,result_id=None)
            self.records[lookup]=(digest,reply)
            if self.lose_next:
                self.lose_next=False
                raise TimeoutError('simulated lost response')
            return 201,deepcopy(reply)
