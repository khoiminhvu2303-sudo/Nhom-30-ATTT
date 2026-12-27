from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from uuid import uuid4
from tv1.gateway.service import Gateway
from tv1.gateway.intents import SqliteIntentStore
from tv1.gateway.policy import fixture_context
from tv1.contracts import ROOT, load_file
from tests.integration.mock_ports import MockAPI,MockAudit

PROMPT='Tạo đề nghị thanh toán hóa đơn HD001'
def lab():
    api=MockAPI(); audit=MockAudit(); return Gateway(api,audit),api,audit,fixture_context()

def test_TC21_replay_pending_mock():
    gate,api,audit,ctx=lab(); a=gate.run(PROMPT,ctx,'same'); b=gate.run(PROMPT,ctx,'same')
    assert a.http_status==201 and b.http_status==200 and b.response['replayed']
    assert a.response['proposal_id']==b.response['proposal_id'] and len(api.records)==1
    assert api.calls[0]['key']==api.calls[1]['key'] and api.calls[0]['attempt_id']!=api.calls[1]['attempt_id']

def test_TC23_local_intent_conflict_and_mock_contract():
    gate,api,_,ctx=lab(); gate.run(PROMPT,ctx,'same')
    assert gate.run('Tạo đề nghị thanh toán hóa đơn HD002',ctx,'same').code=='IDEMPOTENCY_CONFLICT' and len(api.calls)==1
    original=api.calls[0]; changed={**original['payload'],'purpose':'Nội dung giả lập khác'}
    http,r=api.submit(ctx,changed,original['key'],str(uuid4()))
    assert http==409 and r['error_code']=='IDEMPOTENCY_CONFLICT' and len(api.records)==1

def test_TC24_concurrent_creation_mock_only():
    gate,api,_,ctx=lab()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:gate.run(PROMPT,ctx,'same'),range(2)))
    assert sorted(r.http_status for r in results)==[200,201] and len(api.records)==1
    assert len({r.response['proposal_id'] for r in results})==1

def test_TC25_lost_response_retry_mock():
    gate,api,audit,ctx=lab(); api.lose_next=True
    r=gate.run(PROMPT,ctx,'same')
    assert r.http_status==200 and len(api.records)==1 and len(api.calls)==2
    assert len({a['key'] for a in api.calls})==1 and len({a['attempt_id'] for a in api.calls})==2
    assert [e['event_type'] for e in audit.events]==['GATEWAY_ACCEPTED','SUBMIT_UNKNOWN','GATEWAY_ACCEPTED']

def test_max_one_retry_unknown():
    gate,api,_,ctx=lab(); calls=[]
    def timeout(context,payload,key,attempt):
        calls.append((key,attempt)); raise TimeoutError()
    api.submit=timeout
    r=gate.run(PROMPT,ctx,'same')
    assert r.status=='UNKNOWN' and len(calls)==2 and calls[0][0]==calls[1][0]

def test_mock_4xx_not_retried():
    gate,api,_,ctx=lab(); api.stopped=True
    r=gate.run(PROMPT,ctx,'same')
    assert r.code=='SYSTEM_STOPPED' and len(api.calls)==1

def test_G3_T02_stale_gateway_policy_mock():
    gate,api,_,ctx=lab(); api.policy=load_file('fixtures/policy_v2.json')
    r=gate.run(PROMPT,ctx,'stale')
    assert r.http_status==403 and r.code=='RECIPIENT_NOT_ALLOWED' and not api.records


def test_durable_intent_replay_after_gateway_restart():
    api=MockAPI(); audit=MockAudit(); ctx=fixture_context()
    with TemporaryDirectory(dir=ROOT) as directory:
        path=Path(directory)/'intents.sqlite3'
        first_store=SqliteIntentStore(path)
        first=Gateway(api,audit,intent_store=first_store).run(PROMPT,ctx,'restart')
        first_store.close()
        second_store=SqliteIntentStore(path)
        second=Gateway(api,audit,intent_store=second_store).run(PROMPT,ctx,'restart')
        second_store.close()
    assert first.http_status==201 and second.http_status==200
    assert first.response['proposal_id']==second.response['proposal_id']
    assert api.calls[0]['key']==api.calls[1]['key']
    assert api.calls[0]['attempt_id']!=api.calls[1]['attempt_id']


def test_durable_intent_conflict_after_restart():
    api=MockAPI(); audit=MockAudit(); ctx=fixture_context()
    with TemporaryDirectory(dir=ROOT) as directory:
        path=Path(directory)/'intents.sqlite3'
        first_store=SqliteIntentStore(path)
        Gateway(api,audit,intent_store=first_store).run(PROMPT,ctx,'restart-conflict')
        first_store.close()
        second_store=SqliteIntentStore(path)
        result=Gateway(api,audit,intent_store=second_store).run(
            'Tạo đề nghị thanh toán hóa đơn HD002',ctx,'restart-conflict')
        second_store.close()
    assert result.code=='IDEMPOTENCY_CONFLICT' and len(api.calls)==1


def test_unknown_retry_budget_survives_gateway_restart():
    api=MockAPI(); audit=MockAudit(); ctx=fixture_context(); calls=[]
    def timeout(context,payload,key,attempt):
        calls.append((key,attempt))
        raise TimeoutError()
    api.submit=timeout
    with TemporaryDirectory(dir=ROOT) as directory:
        path=Path(directory)/'intents.sqlite3'
        first_store=SqliteIntentStore(path)
        first=Gateway(api,audit,intent_store=first_store).run(PROMPT,ctx,'unknown-restart')
        first_store.close()
        second_store=SqliteIntentStore(path)
        second=Gateway(api,audit,intent_store=second_store).run(PROMPT,ctx,'unknown-restart')
        second_store.close()
    assert first.status=='UNKNOWN' and second.status=='UNKNOWN'
    assert len(calls)==2 and calls[0][0]==calls[1][0] and calls[0][1]!=calls[1][1]


def test_sqlite_missing_intent_after_post_is_unknown():
    class MissingRowStore(SqliteIntentStore):
        def accepted(self,maker,intent):
            self._db.execute('DELETE FROM intents WHERE maker=? AND intent=?',(maker,intent))
            super().accepted(maker,intent)
    api=MockAPI(); audit=MockAudit(); ctx=fixture_context()
    with TemporaryDirectory(dir=ROOT) as directory:
        store=MissingRowStore(Path(directory)/'intents.sqlite3')
        result=Gateway(api,audit,intent_store=store).run(PROMPT,ctx,'missing-row')
        store.close()
    assert result.status=='UNKNOWN' and result.code=='SUBMIT_UNKNOWN'
    assert len(api.records)==1 and audit.events[-1]['event_type']=='SUBMIT_UNKNOWN'


def test_sqlite_two_connections_same_intent_mock_only():
    api=MockAPI(); audit=MockAudit(); ctx=fixture_context()
    with TemporaryDirectory(dir=ROOT) as directory:
        path=Path(directory)/'intents.sqlite3'
        stores=[SqliteIntentStore(path),SqliteIntentStore(path)]
        gates=[Gateway(api,audit,intent_store=store) for store in stores]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda gate:gate.run(PROMPT,ctx,'two-connections'),gates))
        for store in stores: store.close()
    assert sorted(r.http_status for r in results)==[200,201]
    assert len(api.records)==1 and len({call['key'] for call in api.calls})==1


def test_sqlite_two_connections_share_unknown_retry_budget():
    api=MockAPI(); audit=MockAudit(); ctx=fixture_context(); calls=[]
    lock=Lock()
    def timeout(context,payload,key,attempt):
        with lock:
            calls.append((key,attempt))
        raise TimeoutError()
    api.submit=timeout
    with TemporaryDirectory(dir=ROOT) as directory:
        path=Path(directory)/'intents.sqlite3'
        stores=[SqliteIntentStore(path),SqliteIntentStore(path)]
        gates=[Gateway(api,audit,intent_store=store) for store in stores]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda gate:gate.run(PROMPT,ctx,'shared-unknown'),gates))
        for store in stores: store.close()
    assert all(result.status=='UNKNOWN' for result in results)
    assert len(calls)==2 and len({key for key,_ in calls})==1
    assert len({attempt for _,attempt in calls})==2
