"""Strict parsing and closed contract validation for the lab. No network."""
from __future__ import annotations
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class Denied(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)

def load_file(relative: str):
    return json.loads((ROOT / relative).read_text(encoding='utf-8'))

def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Denied('SCHEMA_INVALID')
        result[key] = value
    return result

def _no_constant(_):
    raise Denied('SCHEMA_INVALID')

def parse_json(raw: bytes, limit: int = 8192):
    if type(raw) is not bytes or len(raw) > limit:
        raise Denied('PAYLOAD_TOO_LARGE')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_pairs,
                          parse_constant=_no_constant)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise Denied('SCHEMA_INVALID') from exc

def safe_text(value):
    return type(value) is str and not any(unicodedata.category(c) in {'Cc','Cs'} for c in value)

def validate(name, value):
    from jsonschema import Draft202012Validator, FormatChecker
    validator = Draft202012Validator(load_file(f'contracts/{name}.schema.json'), format_checker=FormatChecker())
    if not validator.is_valid(value):
        raise Denied('SCHEMA_INVALID')
    return value

def normalize_payload(value):
    if type(value) is not dict or set(value) != {'invoice_id','recipient_id','amount_vnd','currency','purpose'}:
        raise Denied('SCHEMA_INVALID')
    if type(value['amount_vnd']) is not int:
        raise Denied('SCHEMA_INVALID')
    for k in ('invoice_id','recipient_id','currency','purpose'):
        if not safe_text(value[k]):
            raise Denied('SCHEMA_INVALID')
    if not re.fullmatch(r'HD[0-9]{3}',value['invoice_id']) or not re.fullmatch(r'NCC[0-9]{3}',value['recipient_id']):
        raise Denied('SCHEMA_INVALID')
    value = {**value, 'purpose':unicodedata.normalize('NFC',value['purpose'].strip())}
    validate('tool',value)
    return value

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def validate_error_reply(reply, attempt_id):
    """Require the draft F03 error shape and bind it to this POST attempt."""
    if type(reply) is not dict or set(reply)!={'error_code','message','attempt_id','correlation_id'}:
        raise Denied('SCHEMA_INVALID')
    codes=load_file('contracts/event.schema.json')['properties']['reason_code']['enum']
    if (reply['error_code'] not in codes or reply['error_code']=='OK' or
        not safe_text(reply['message']) or len(reply['message'])>200 or
        reply['attempt_id']!=attempt_id or
        (reply['correlation_id'] is not None and
         (not safe_text(reply['correlation_id']) or not 1<=len(reply['correlation_id'])<=128))):
        raise Denied('SCHEMA_INVALID')
    return reply['error_code']
