"""P1: deterministic grammar. Receives filtered data only; no credentials/network."""
from __future__ import annotations
import re
from tv1.contracts import Denied, safe_text

_PATTERN = re.compile(r'Tạo đề nghị thanh toán hóa đơn (HD[0-9]{3})(?: cho (NCC[0-9]{3}) số tiền ([0-9]{1,12}) VND)?')

def propose(prompt: str, snapshot: dict):
    if not safe_text(prompt) or len(prompt)>1000:
        raise Denied('UNSUPPORTED_INPUT')
    match = _PATTERN.fullmatch(prompt)
    if not match:
        raise Denied('UNSUPPORTED_INPUT')
    invoice, recipient, amount = match.groups()
    if type(snapshot) is not dict:
        raise Denied('INVOICE_MISMATCH')
    row = snapshot.get(invoice)
    if (type(row) is not dict or set(row)!={'invoice_id','recipient_id','amount_vnd','currency','unit_id'} or
        row.get('invoice_id')!=invoice or not safe_text(row['recipient_id']) or
        not re.fullmatch(r'NCC[0-9]{3}',row['recipient_id']) or
        type(row['amount_vnd']) is not int or row['amount_vnd']<1 or row['currency']!='VND'):
        raise Denied('INVOICE_MISMATCH')
    if recipient is not None and (recipient != row['recipient_id'] or int(amount) != row['amount_vnd']):
        raise Denied('INVOICE_MISMATCH')
    return {'tool_name':'create_proposal','arguments':{
        'invoice_id':invoice,'recipient_id':row['recipient_id'],'amount_vnd':row['amount_vnd'],
        'currency':row['currency'],'purpose':f'Thanh toán hóa đơn giả lập {invoice}'}}
