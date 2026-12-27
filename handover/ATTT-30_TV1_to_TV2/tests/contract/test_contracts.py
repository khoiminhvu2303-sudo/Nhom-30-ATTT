from pathlib import Path
import json
import yaml
from jsonschema import Draft202012Validator
from tv1.contracts import ROOT,load_file

def test_schemas_meta_validate():
    for p in (ROOT/'contracts').glob('*.schema.json'):
        Draft202012Validator.check_schema(json.loads(p.read_text(encoding='utf-8')))

def test_openapi_local_refs_exist():
    api=yaml.safe_load((ROOT/'contracts/openapi.yaml').read_text(encoding='utf-8'))
    assert api['openapi']=='3.1.0' and len(api['paths'])==5
    def check(obj):
        if isinstance(obj,dict):
            for k,v in obj.items():
                if k=='$ref': assert v.startswith('./') and (ROOT/'contracts'/v[2:]).is_file()
                else: check(v)
        elif isinstance(obj,list):
            for x in obj: check(x)
    check(api)
    assert set(api['paths'])=={'/sandbox/proposals','/sandbox/proposals/{id}','/sandbox/proposals/{id}/reauth','/sandbox/proposals/{id}/decision','/sandbox/audit/ingest'}

def test_fixture_exact_and_test_ids():
    p=load_file('fixtures/policy.json'); assert p=={'policy_version':1,'currency':'VND','min_amount_vnd':1,'max_amount_vnd':5000000,'allowed_recipients':['NCC001','NCC002']}
    invoices=load_file('fixtures/invoices.json')
    assert [r['amount_vnd'] for r in invoices]==[2500000,1000000,1,5000000,5000001,10000000,1000000,1000000]
    ids=[r['test_id'] for r in load_file('fixtures/test_plan.json')]
    assert ids==[f'TC{i:02}' for i in range(1,26)]+[f'A{i:02}' for i in range(1,4)]+[f'K{i:02}' for i in range(1,4)]+[f'X{i:02}' for i in range(1,6)]
    assert all(r['formal_status']=='NOT_RUN' and r['actual'] is None for r in load_file('fixtures/test_plan.json'))
