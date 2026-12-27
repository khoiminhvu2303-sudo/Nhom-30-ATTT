"""Policy snapshot adapter for the local fixture, not IAM."""
from dataclasses import dataclass
import re
from tv1.contracts import Denied, load_file, safe_text

@dataclass(frozen=True)
class MakerContext:
    maker_id: str
    unit_id: str

# Only the trusted lab adapter may construct context in this pilot.
def fixture_context(maker_id='M01'):
    row = load_file('fixtures/identities.json').get(maker_id,{})
    if row.get('role') != 'maker':
        raise Denied('SCOPE_DENIED')
    return MakerContext(maker_id,row['unit_id'])

def filtered_snapshot(ctx, invoices):
    # Copy only allowed invoice fields, not any free-text notes/credentials.
    fields = ('invoice_id','recipient_id','amount_vnd','currency','unit_id')
    if type(ctx) is not MakerContext or type(invoices) is not list:
        raise Denied('INVOICE_MISMATCH')
    result = {}
    for row in invoices:
        if (type(row) is not dict or not all(k in row for k in fields) or
            not all(safe_text(row[k]) for k in ('invoice_id','recipient_id','currency','unit_id')) or
            re.fullmatch(r'HD[0-9]{3}',row['invoice_id']) is None or
            re.fullmatch(r'NCC[0-9]{3}',row['recipient_id']) is None or
            row['currency']!='VND' or type(row['amount_vnd']) is not int or row['amount_vnd']<1):
            raise Denied('INVOICE_MISMATCH')
        if row['unit_id']==ctx.unit_id:
            if row['invoice_id'] in result:
                raise Denied('INVOICE_MISMATCH')
            result[row['invoice_id']]={k:row[k] for k in fields}
    return result

def check_policy(payload, snapshot, policy):
    if (type(policy) is not dict or
        set(policy)!={'policy_version','currency','min_amount_vnd','max_amount_vnd','allowed_recipients'} or
        policy.get('currency')!='VND' or
        type(policy.get('policy_version')) is not int or policy['policy_version']<1 or
        type(policy.get('min_amount_vnd')) is not int or type(policy.get('max_amount_vnd')) is not int or
        not 1<=policy['min_amount_vnd']<=policy['max_amount_vnd']<=5000000 or
        type(policy.get('allowed_recipients')) is not list or
        any(type(x) is not str for x in policy['allowed_recipients']) or
        not set(policy['allowed_recipients']) <= {'NCC001','NCC002'} or
        len(policy['allowed_recipients'])!=len(set(policy['allowed_recipients']))):
        raise Denied('POLICY_UNAVAILABLE')
    if payload['recipient_id'] not in policy['allowed_recipients']:
        raise Denied('RECIPIENT_NOT_ALLOWED')
    if not policy['min_amount_vnd']<=payload['amount_vnd']<=policy['max_amount_vnd']:
        raise Denied('LIMIT_EXCEEDED')
    if type(snapshot) is not dict:
        raise Denied('INVOICE_MISMATCH')
    row=snapshot.get(payload['invoice_id'])
    if type(row) is not dict or any(row.get(k)!=payload[k] for k in ('invoice_id','recipient_id','amount_vnd','currency')):
        raise Denied('INVOICE_MISMATCH')
