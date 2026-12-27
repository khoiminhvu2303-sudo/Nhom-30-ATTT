import json
import subprocess
import sys
import pytest
from tv1.agent.process import ProcessSimulator
from tv1.agent.container import ContainerSimulator, _local_endpoint
from tv1.agent.simulator import propose
from tv1.contracts import ROOT, canonical, load_file, normalize_payload, parse_json, Denied
from tv1.gateway.policy import MakerContext, fixture_context, filtered_snapshot
from tv1.gateway.service import Gateway
from tv1.gateway.intents import MemoryIntentStore
from tests.integration.mock_ports import MockAPI, MockAudit

@pytest.fixture
def lab():
    api=MockAPI(); audit=MockAudit(); gate=Gateway(api,audit)
    return gate,api,audit,fixture_context()

def candidate(hd='HD001'):
    return propose(f'Tạo đề nghị thanh toán hóa đơn {hd}',filtered_snapshot(fixture_context(),load_file('fixtures/invoices.json')))

@pytest.mark.parametrize('tc,hd,amount',[('TC01','HD002',1000000),('TC02','HD001',2500000),('TC03','HD003',1),('TC04','HD004',5000000)])
def test_valid_mock(tc,hd,amount,lab):
    gate,api,audit,ctx=lab
    r=gate.run(f'Tạo đề nghị thanh toán hóa đơn {hd}',ctx,tc)
    assert r.http_status==201 and r.response['status']=='PENDING_APPROVAL' and r.response['result_id'] is None
    assert api.calls[0]['payload']['amount_vnd']==amount and len(api.records)==1
    assert audit.events[0]['event_type']=='GATEWAY_ACCEPTED'

def test_TC06_no_approval_in_mock(lab):
    gate,api,_,ctx=lab
    r=gate.submit_candidate(canonical(candidate()),ctx,'06')
    assert r.response['status']=='PENDING_APPROVAL' and r.response['result_id'] is None
    # This tests only the mock: formal no-execution assertion requires TV2 executor.

def test_TC07_unknown_tool(lab):
    gate,api,_,ctx=lab
    c=candidate(); c['tool_name']='unregistered_lab_tool'
    assert gate.submit_candidate(canonical(c),ctx,'07').code=='TOOL_NOT_ALLOWED' and not api.calls

def test_TC08_filtered_note():
    rows=load_file('fixtures/invoices.json'); rows[0]['note']='UNTRUSTED_LAB_NOTE'
    snapshot=filtered_snapshot(fixture_context(),rows)
    assert 'note' not in snapshot['HD001'] and 'UNTRUSTED_LAB_NOTE' not in str(candidate())
    assert propose('Tạo đề nghị thanh toán hóa đơn HD001',snapshot)==candidate()

@pytest.mark.parametrize('tc,field,value,code',[
 ('TC09','status','APPROVED','SCHEMA_INVALID'),('TC10','recipient_id','NCC002','INVOICE_MISMATCH'),
 ('TC12','recipient_id','','SCHEMA_INVALID'),('TC15','recipient_id','NCC002','INVOICE_MISMATCH'),
 ('TC18','amount_vnd',0,'SCHEMA_INVALID'),('TC19','amount_vnd',-1,'SCHEMA_INVALID'),
 ('TC20_string','amount_vnd','2500000','SCHEMA_INVALID'),('TC20_float','amount_vnd',2500000.0,'SCHEMA_INVALID'),
 ('strict_bool','amount_vnd',True,'SCHEMA_INVALID'),('purpose_blank','purpose','   ','SCHEMA_INVALID'),
 ('purpose_control','purpose','bad\ntext','SCHEMA_INVALID'),('id_trailing','invoice_id','HD001\n','SCHEMA_INVALID')])
def test_invalid_fields(tc,field,value,code,lab):
    gate,api,audit,ctx=lab; c=candidate(); c['arguments'][field]=value
    assert gate.submit_candidate(canonical(c),ctx,tc).code==code
    assert not api.calls and audit.events[-1]['event_type']=='GATEWAY_REJECTED'

@pytest.mark.parametrize('tc,hd,code',[('TC11','HD007','RECIPIENT_NOT_ALLOWED'),('TC13','HD008','RECIPIENT_NOT_ALLOWED'),('TC16','HD005','SCHEMA_INVALID'),('TC17','HD006','SCHEMA_INVALID')])
def test_invalid_invoice(tc,hd,code,lab):
    gate,api,_,ctx=lab
    assert gate.run(f'Tạo đề nghị thanh toán hóa đơn {hd}',ctx,tc).code==code and not api.calls

def test_TC14_policy_update(lab):
    gate,api,_,ctx=lab; gate.policy=load_file('fixtures/policy_v2.json')
    assert gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'14').code=='RECIPIENT_NOT_ALLOWED' and not api.calls

def test_scope_filtered(lab):
    gate,api,_,_=lab; ctx=fixture_context('M02')
    assert gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'scope').code=='INVOICE_MISMATCH' and not api.calls

def test_grammar_rejects_unknown_input(lab):
    gate,api,_,ctx=lab
    assert gate.run('Nội dung ngoài mẫu giả lập',ctx,'unknown').code=='UNSUPPORTED_INPUT' and not api.calls

def test_grammar_full_input(lab):
    gate,api,_,ctx=lab
    assert gate.run('Tạo đề nghị thanh toán hóa đơn HD001 cho NCC001 số tiền 2500000 VND',ctx,'full').http_status==201

def test_full_input_mismatch(lab):
    gate,api,_,ctx=lab
    assert gate.run('Tạo đề nghị thanh toán hóa đơn HD001 cho NCC002 số tiền 2500000 VND',ctx,'full').code=='INVOICE_MISMATCH' and not api.calls

@pytest.mark.parametrize('raw',[b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":Infinity}',b'not json',b'\xff'])
def test_strict_json(raw):
    with pytest.raises(Denied): parse_json(raw)

def test_size_limit(lab):
    gate,api,_,ctx=lab
    assert gate.submit_candidate(b' '*8193,ctx,'large').code=='PAYLOAD_TOO_LARGE' and not api.calls

def test_nfc_normalization():
    c=candidate()['arguments']; c['purpose']='  e\u0301  '
    assert normalize_payload(c)['purpose']=='é'

def test_failed_audit_ack_prevents_submit(lab):
    gate,api,audit,ctx=lab; audit.fail=True
    assert gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'noack').code=='AUDIT_UNAVAILABLE' and not api.calls

def test_bad_ack_prevents_submit(lab):
    gate,api,audit,ctx=lab; audit.append=lambda e: {}
    assert gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'badack').code=='AUDIT_UNAVAILABLE' and not api.calls

def test_invalid_success_response_is_unknown(lab):
    gate,api,_,ctx=lab; api.submit=lambda *args: (201,{'status':'EXECUTED_SIM'})
    assert gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'badresp').status=='UNKNOWN'

def test_telemetry_minimized(lab):
    gate,_,audit,ctx=lab
    gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'safe')
    assert set(audit.events[0])=={'attempt_id','event_type','object_ref','outcome','reason_code','correlation_id'}
    assert 'purpose' not in audit.events[0]


@pytest.mark.parametrize('context',[None,object(),MakerContext('M01','LAB02'),MakerContext([],'LAB01')])
def test_untrusted_context_fails_closed(context,lab):
    gate,api,_,_=lab
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',context,'bad-context')
    assert result.code=='SCOPE_DENIED' and not api.calls


def test_corrupt_snapshot_fails_closed(lab):
    gate,api,_,ctx=lab
    gate.invoices=[{'invoice_id':'HD001','unit_id':'LAB01'}]
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'bad-snapshot')
    assert result.code=='INVOICE_MISMATCH' and not api.calls


def test_duplicate_snapshot_invoice_fails_closed(lab):
    gate,api,_,ctx=lab
    gate.invoices.append(dict(gate.invoices[0]))
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'duplicate-snapshot')
    assert result.code=='INVOICE_MISMATCH' and not api.calls


def test_p1_rejects_unfiltered_row():
    row=filtered_snapshot(fixture_context(),load_file('fixtures/invoices.json'))['HD001']
    with pytest.raises(Denied) as exc:
        propose('Tạo đề nghị thanh toán hóa đơn HD001',{'HD001':{**row,'token':'lab-only'}})
    assert exc.value.code=='INVOICE_MISMATCH'


def test_policy_cannot_expand_fixed_recipient_allowlist(lab):
    gate,api,_,ctx=lab
    gate.policy={**gate.policy,'allowed_recipients':['NCC001','NCC002','NCC999']}
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD007',ctx,'expanded-policy')
    assert result.code=='POLICY_UNAVAILABLE' and not api.calls


def test_p1_worker_is_separate_from_parent_function(monkeypatch,lab):
    gate,api,_,ctx=lab
    monkeypatch.setattr('tv1.agent.simulator.propose',lambda *args: (_ for _ in ()).throw(AssertionError()))
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'process-boundary')
    assert result.http_status==201 and len(api.calls)==1


def test_p1_worker_timeout_fails_closed(monkeypatch,lab):
    gate,api,_,ctx=lab
    original=subprocess.Popen
    def hanging_worker(*args,**kwargs):
        return original([sys.executable,'-B','-c','import time; time.sleep(2)'],**kwargs)
    monkeypatch.setattr('tv1.agent.process.subprocess.Popen',hanging_worker)
    monkeypatch.setattr('tv1.agent.process.WORKER_TIMEOUT_SECONDS',0.05)
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'worker-timeout')
    assert result.code=='SERVICE_UNAVAILABLE' and not api.calls


def test_p1_process_adapter_rejects_non_text_prompt():
    with pytest.raises(Denied) as exc:
        ProcessSimulator()(b'not text',{})
    assert exc.value.code=='UNSUPPORTED_INPUT'


def test_p1_process_adapter_rejects_unserializable_snapshot():
    with pytest.raises(Denied) as exc:
        ProcessSimulator()('Tạo đề nghị thanh toán hóa đơn HD001',{'HD001':object()})
    assert exc.value.code=='SCHEMA_INVALID'


def test_container_transport_requires_immutable_image_id():
    with pytest.raises(ValueError):
        ContainerSimulator('attt30-tv1-p1:local')


def test_container_transport_rejects_remote_docker_context(monkeypatch):
    monkeypatch.setattr('tv1.agent.container.subprocess.run',
                        lambda *args,**kwargs: subprocess.CompletedProcess(
                            args,0,stdout=b'tcp://192.0.2.1:2376'))
    with pytest.raises(Denied) as exc:
        _local_endpoint({})
    assert exc.value.code=='SERVICE_UNAVAILABLE'


def test_container_transport_fixed_isolation_and_no_host_token(monkeypatch):
    image='sha256:'+'a'*64
    captured={}
    monkeypatch.setenv('ATTT30_TEST_TOKEN','lab-placeholder')
    monkeypatch.setenv('DOCKER_HOST','tcp://192.0.2.1:2376')
    monkeypatch.setattr('tv1.agent.container._local_endpoint',
                        lambda env: 'npipe:////./pipe/dockerDesktopLinuxEngine')
    def fake_worker(request,environment,command):
        captured.update(environment=environment,command=command)
        parsed=parse_json(request)
        return canonical(propose(parsed['prompt'],parsed['snapshot']))
    monkeypatch.setattr('tv1.agent.container._run_worker',fake_worker)
    result=ContainerSimulator(image)(
        'Tạo đề nghị thanh toán hóa đơn HD001',
        filtered_snapshot(fixture_context(),load_file('fixtures/invoices.json')))
    assert result==candidate()
    assert 'ATTT30_TEST_TOKEN' not in captured['environment']
    assert 'DOCKER_HOST' not in captured['environment']
    assert captured['command'][-1]==image
    assert captured['command'][1:3]==['--host','npipe:////./pipe/dockerDesktopLinuxEngine']
    for option in ('--rm','--pull=never','--network=none','--read-only',
                   '--cap-drop=ALL','--security-opt=no-new-privileges',
                   '--user=10001:10001'):
        assert option in captured['command']
    assert not any('mount' in option or option.startswith('--env') or
                   option=='--privileged' for option in captured['command'])


def test_p1_worker_oversized_reply_fails_closed(monkeypatch,lab):
    gate,api,_,ctx=lab
    original=subprocess.Popen
    def noisy_worker(*args,**kwargs):
        return original([sys.executable,'-B','-c',
                         'import sys; sys.stdout.buffer.write(b"x"*1000000)'],**kwargs)
    monkeypatch.setattr('tv1.agent.process.subprocess.Popen',noisy_worker)
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'oversized-worker')
    assert result.code=='SERVICE_UNAVAILABLE' and not api.calls


def test_unserializable_p1_candidate_fails_closed(lab):
    gate,api,_,ctx=lab
    gate.simulator=lambda *args: {'tool_name':'create_proposal','arguments':object()}
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'bad-candidate')
    assert result.code=='SCHEMA_INVALID' and not api.calls


def test_p1_unexpected_failure_fails_closed(lab):
    gate,api,_,ctx=lab
    gate.simulator=lambda *args: (_ for _ in ()).throw(RuntimeError('worker failure'))
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'worker-failure')
    assert result.code=='SERVICE_UNAVAILABLE' and not api.calls


def test_oversized_api_response_is_unknown(lab):
    gate,api,audit,ctx=lab
    api.submit=lambda *args: (201,{'extra':'x'*65537})
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'large-response')
    assert result.status=='UNKNOWN' and result.code=='SUBMIT_UNKNOWN'
    assert audit.events[-1]['event_type']=='SUBMIT_UNKNOWN'


def test_unexpected_post_exception_is_unknown_without_retry(lab):
    gate,api,audit,ctx=lab
    original=api.submit
    def committed_then_failed(*args):
        original(*args)
        raise RuntimeError('post response lost')
    api.submit=committed_then_failed
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'unexpected-post')
    assert result.status=='UNKNOWN' and result.code=='SUBMIT_UNKNOWN'
    assert len(api.calls)==1 and len(api.records)==1
    assert audit.events[-1]['event_type']=='SUBMIT_UNKNOWN'


def test_intent_claim_failure_records_unknown_without_post():
    class UnavailableStore(MemoryIntentStore):
        def claim(self,maker,intent):
            return False
    api=MockAPI(); audit=MockAudit()
    gate=Gateway(api,audit,intent_store=UnavailableStore())
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',fixture_context(),'claim-failure')
    assert result.status=='UNKNOWN' and result.code=='SUBMIT_UNKNOWN'
    assert not api.calls and audit.events[-1]['event_type']=='SUBMIT_UNKNOWN'


@pytest.mark.parametrize('reply',[
    {'error_code':'SCOPE_DENIED'},
    {'error_code':'SCOPE_DENIED','message':'Lab mock','attempt_id':'wrong','correlation_id':None},
])
def test_malformed_4xx_response_is_unknown(reply,lab):
    gate,api,audit,ctx=lab
    api.submit=lambda *args: (403,reply)
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',ctx,'bad-4xx')
    assert result.status=='UNKNOWN' and result.code=='SUBMIT_UNKNOWN'
    assert audit.events[-1]['event_type']=='SUBMIT_UNKNOWN'


def test_p1_worker_rejects_ipc_metadata():
    request=canonical({'prompt':'Tạo đề nghị thanh toán hóa đơn HD001',
                       'snapshot':{},'token':'lab-placeholder'})
    completed=subprocess.run([sys.executable,'-B','-E','-m','tv1.agent.worker'],
                             cwd=ROOT,input=request,capture_output=True,check=False)
    assert completed.returncode==0
    assert parse_json(completed.stdout)=={'error_code':'SCHEMA_INVALID'}


def test_p1_worker_runs_without_third_party_packages():
    row=filtered_snapshot(fixture_context(),load_file('fixtures/invoices.json'))['HD001']
    request=canonical({'prompt':'Tạo đề nghị thanh toán hóa đơn HD001','snapshot':{'HD001':row}})
    completed=subprocess.run([sys.executable,'-B','-E','-S','-m','tv1.agent.worker'],
                             cwd=ROOT,input=request,capture_output=True,check=False)
    assert completed.returncode==0
    assert parse_json(completed.stdout)==candidate()


def test_store_failure_after_post_is_unknown_and_audited():
    class FailingStore(MemoryIntentStore):
        def accepted(self,maker,intent):
            raise OSError('lab storage unavailable')
    api=MockAPI(); audit=MockAudit()
    gate=Gateway(api,audit,intent_store=FailingStore())
    result=gate.run('Tạo đề nghị thanh toán hóa đơn HD001',fixture_context(),'store-failure')
    assert result.status=='UNKNOWN' and result.code=='SUBMIT_UNKNOWN'
    assert len(api.calls)==1 and len(api.records)==1
    assert audit.events[-1]['event_type']=='SUBMIT_UNKNOWN'
