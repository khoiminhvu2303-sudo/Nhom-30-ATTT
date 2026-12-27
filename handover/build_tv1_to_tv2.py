"""Build the offline TV1-to-TV2 handover from an explicit source allowlist."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'handover' / 'ATTT-30_TV1_to_TV2'
ARCHIVE = PACKAGE.with_suffix('.zip')
SOURCES = (
    'requirements-dev.txt', 'pyproject.toml',
    'tv1/__init__.py', 'tv1/contracts.py', 'tv1/demo.py',
    'tv1/agent/__init__.py', 'tv1/agent/simulator.py',
    'tv1/agent/process.py', 'tv1/agent/worker.py',
    'tv1/gateway/__init__.py', 'tv1/gateway/ports.py',
    'tv1/gateway/policy.py', 'tv1/gateway/intents.py', 'tv1/gateway/service.py',
    'contracts/tool.schema.json', 'contracts/envelope.schema.json',
    'contracts/proposal.response.schema.json', 'contracts/event.schema.json',
    'contracts/audit.ack.schema.json', 'contracts/openapi.yaml',
    'fixtures/invoices.json', 'fixtures/identities.json',
    'fixtures/policy.json', 'fixtures/policy_v2.json',
    'fixtures/prompts.json', 'fixtures/test_plan.json',
    'fixtures/extended_test_plan.json', 'fixtures/mock_coverage.json',
    'tests/__init__.py', 'tests/conftest.py',
    'tests/unit/test_simulator_gateway.py',
    'tests/contract/test_contracts.py',
    'tests/integration/__init__.py',
    'tests/integration/mock_ports.py',
    'tests/integration/test_mock_integration.py',
    'docs/TV1_Integration_Interface_Review.md',
    'docs/decision_log.md',
    'evidence/G4_2026-12-27_tv1_continuation.xml',
)


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def prepare() -> None:
    if PACKAGE.exists() or ARCHIVE.exists():
        raise FileExistsError('Handover destination already exists; preserve and inspect it first')
    for relative in SOURCES:
        source = ROOT / relative
        if not source.is_file():
            raise FileNotFoundError(source)
        target = PACKAGE / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    sys.path.insert(0, str(ROOT))
    from tv1.agent.simulator import propose
    from tv1.contracts import load_file, normalize_payload, validate, validate_error_reply
    from tv1.gateway.policy import filtered_snapshot, fixture_context
    from tv1.gateway.service import Gateway
    from tests.integration.mock_ports import MockAPI, MockAudit

    context = fixture_context()
    snapshot = filtered_snapshot(context, load_file('fixtures/invoices.json'))
    envelope = propose('Tạo đề nghị thanh toán hóa đơn HD001', snapshot)
    body = normalize_payload(envelope['arguments'])
    api, audit = MockAPI(), MockAudit()
    outcome = Gateway(api, audit).run('Tạo đề nghị thanh toán hóa đơn HD001', context, 'handover-example')
    if outcome.http_status != 201 or not audit.events:
        raise RuntimeError('Synthetic example did not produce a pending proposal')
    event = audit.events[0]
    ack = MockAudit().append(event)
    bad_envelope = propose('Tạo đề nghị thanh toán hóa đơn HD007', snapshot)
    bad_body = normalize_payload(bad_envelope['arguments'])
    attempt = str(uuid4())
    error_http, error = MockAPI().submit(context, bad_body, str(uuid4()), attempt)
    if error_http != 403 or validate_error_reply(error, attempt) != 'RECIPIENT_NOT_ALLOWED':
        raise RuntimeError('Synthetic F03 error example is invalid')
    for name, value, schema in (
        ('f02_envelope.json', envelope, 'envelope'),
        ('f03_body.json', body, 'tool'),
        ('f03_response_201.json', outcome.response, 'proposal.response'),
        ('f06_event.json', event, 'event'),
        ('f06_ack.json', ack, 'audit.ack'),
    ):
        validate(schema, value)
        write_json(PACKAGE / 'examples' / name, value)
    write_json(PACKAGE / 'examples' / 'f03_error_403.json', error)
    (PACKAGE / 'README.md').write_text(README, encoding='utf-8')
    print(f'PREPARED {len(SOURCES)} source files and 6 synthetic examples')


def run_tests() -> None:
    if not PACKAGE.is_dir():
        raise FileNotFoundError(PACKAGE)
    command = [sys.executable, '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
               '--junitxml=evidence/handover_package_pytest.xml']
    result = subprocess.run(command, cwd=PACKAGE, text=True, capture_output=True,
                            encoding='utf-8', errors='replace', check=False)
    output = result.stdout + result.stderr
    (PACKAGE / 'evidence' / 'handover_package_pytest.txt').write_text(
        'Python ' + platform.python_version() + '\n' +
        'Command: python -B -m pytest -q -p no:cacheprovider '
        '--junitxml=evidence/handover_package_pytest.xml\n' + output,
        encoding='utf-8')
    print(output.strip())
    if result.returncode:
        raise RuntimeError(f'Package pytest exited {result.returncode}')
    demo = subprocess.run([sys.executable, '-B', '-m', 'tv1.demo'], cwd=PACKAGE,
                          text=True, capture_output=True, encoding='utf-8',
                          errors='replace', check=False)
    (PACKAGE / 'evidence' / 'handover_package_demo.txt').write_text(
        'Python ' + platform.python_version() + '\n' +
        'Command: python -B -m tv1.demo\n' + demo.stdout + demo.stderr,
        encoding='utf-8')
    print('DEMO', 'PASS' if demo.returncode == 0 and 'MOCK ONLY' in demo.stdout else 'FAIL')
    if demo.returncode or 'MOCK ONLY' not in demo.stdout:
        raise RuntimeError('Package mock demo failed')


def junit_cases() -> list[ET.Element]:
    path = PACKAGE / 'evidence' / 'handover_package_pytest.xml'
    root = ET.parse(path).getroot()
    cases = root.findall('.//testcase')
    if len(cases) != 67 or any(case.find(tag) is not None for case in cases
                               for tag in ('failure', 'error', 'skipped')):
        raise RuntimeError('Package test count/result differs from the verified 67/67')
    return cases


def make_matrix(cases: list[ET.Element]) -> Counter:
    formal = json.loads((PACKAGE / 'fixtures' / 'test_plan.json').read_text(encoding='utf-8'))
    variants = json.loads((PACKAGE / 'fixtures' / 'extended_test_plan.json').read_text(encoding='utf-8'))
    if len(formal) != 36 or len(variants) != 3 or any(
            item['formal_status'] != 'NOT_RUN' or item['actual'] is not None for item in formal):
        raise RuntimeError('Formal test plan is not the unchanged NOT_RUN baseline')
    fields = ('row_type', 'id', 'related_formal_id', 'scope', 'status', 'owner',
              'fixture_or_file', 'expected', 'notes')
    rows = []
    counts = Counter()
    for item in formal:
        rows.append(('FORMAL_NV03', item['test_id'], '', 'SYSTEM_INTEGRATION',
                     'NOT_RUN', item['owner'], item['fixture'], item['expected'],
                     'Không suy PASS từ pytest offline/mock'))
    for item in variants:
        if item['formal_status'] != 'NOT_RUN':
            raise RuntimeError('G3 variant status changed')
        rows.append(('G3_VARIANT', item['test_id'], '', 'SYSTEM_INTEGRATION',
                     'NOT_RUN', 'Cả nhóm', item['description'], '',
                     'Biến thể tách riêng, không tăng 36 mã gốc'))
    for case in cases:
        classname, name = case.get('classname', ''), case.get('name', '')
        if '.contract.' in classname:
            scope = 'OFFLINE_CONTRACT'
        elif '.integration.' in classname:
            scope = 'OFFLINE_MOCK_INTEGRATION'
        elif '.unit.' in classname:
            scope = 'OFFLINE_UNIT'
        else:
            raise RuntimeError(f'Unknown pytest group: {classname}')
        counts[scope] += 1
        match = re.search(r'(TC\d{2}|A\d{2}|K\d{2}|X\d{2})', name)
        rows.append(('PYTEST_INSTANCE', f'{classname}::{name}',
                     match.group(1) if match else '', scope, 'PASS_OFFLINE',
                     'TV1', classname, '', 'Không phải kết quả NV03'))
    with (PACKAGE / 'TEST_CASE_MATRIX.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)
    return counts


def security_scan() -> None:
    prohibited_parts = {'secrets', '.venv', '__pycache__', '.local', 'initdb'}
    prohibited_suffixes = {'.pem', '.key', '.pfx', '.p12', '.sqlite', '.db', '.pyc'}
    secret_pattern = re.compile(
        rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|'
        rb'postgres(?:ql)?://[^\s/@:]+:[^\s/@]+@|'
        rb'\b(?:sk-|ghp_)[A-Za-z0-9_-]{20,}', re.IGNORECASE)
    for path in PACKAGE.rglob('*'):
        if not path.is_file():
            continue
        relative = path.relative_to(PACKAGE)
        if (any(part.lower() in prohibited_parts for part in relative.parts) or
            path.suffix.lower() in prohibited_suffixes or
            path.name.lower().startswith('.env')):
            raise RuntimeError(f'Forbidden handover path: {relative}')
        if secret_pattern.search(path.read_bytes()):
            raise RuntimeError(f'Possible credential in handover: {relative}')


def finalize() -> None:
    cases = junit_cases()
    counts = make_matrix(cases)
    report = REPORT.format(python=platform.python_version(),
                           unit=counts['OFFLINE_UNIT'],
                           contract=counts['OFFLINE_CONTRACT'],
                           mock=counts['OFFLINE_MOCK_INTEGRATION'])
    (PACKAGE / 'HANDOVER_REPORT.md').write_text(report, encoding='utf-8')
    (PACKAGE / 'GROUP_LEAD_UPDATE.md').write_text(GROUP_LEAD_UPDATE, encoding='utf-8')
    security_scan()
    files = sorted((p for p in PACKAGE.rglob('*') if p.is_file() and p.name != 'manifest.sha256'),
                   key=lambda p: p.relative_to(PACKAGE).as_posix())
    manifest = ''.join(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  '
                       f'{path.relative_to(PACKAGE).as_posix()}\n' for path in files)
    (PACKAGE / 'manifest.sha256').write_text(manifest, encoding='ascii')
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(PACKAGE.rglob('*')):
            if path.is_file():
                archive.write(path, f'{PACKAGE.name}/{path.relative_to(PACKAGE).as_posix()}')
    print(f'FINALIZED {len(files)+1} files; {len(cases)} offline tests; '
          f'36 formal NOT_RUN; ZIP {ARCHIVE.stat().st_size} bytes')


README = '''# ATTT-30 — TV1 → TV2, gói bàn giao G4 offline

Gói này xuất trực tiếp từ mã TV1 hiện tại. Chỉ có tool `create_proposal`, dữ liệu hóa đơn giả lập và test offline. Không có token, API thật, PostgreSQL runtime hay chức năng duyệt/thực thi. D06 vẫn là đề xuất.

## Thành phần TV2 nhận

- `examples/f02_envelope.json`: envelope P1 → P2; `examples/f03_body.json`: body 5 trường P2 → P3. Hai tệp được sinh bằng parser/snapshot fixture của repo và kiểm schema.
- `contracts/`: 5 JSON Schema và OpenAPI 3.1 dự thảo 5 path. F03 chỉ dùng `POST /sandbox/proposals` ở TV1; F06 dùng `POST /sandbox/audit/ingest` qua telemetry adapter, không là tool P1.
- `examples/f03_response_201.json`, `f03_error_403.json`, `f06_event.json`, `f06_ack.json`: ví dụ sinh từ mock, không phải phản hồi TV2/P8 thật.
- `tv1/`, `fixtures/`, `tests/`: mã P1/P2 và bộ kiểm thử liên quan; `TEST_CASE_MATRIX.csv` phân biệt 67 pytest offline với 36 mã NV03 và 3 biến thể chưa chạy.
- `HANDOVER_REPORT.md`, `docs/TV1_Integration_Interface_Review.md`, `evidence/` và `manifest.sha256`: phạm vi, điểm cần xác nhận và bằng chứng.

## Chạy độc lập trên Windows PowerShell

Giải nén ZIP; mở PowerShell tại thư mục `ATTT-30_TV1_to_TV2` được giải nén. Dùng Python 3.12. Dependency trực tiếp được pin trong `requirements-dev.txt`; một máy sạch cần cài gói từ nguồn được nhóm cho phép, gói này không kèm wheelhouse.

```powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements-dev.txt
.\\.venv\\Scripts\\python.exe -m pip check
.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider --junitxml=evidence\\tv2_local_pytest.xml
.\\.venv\\Scripts\\python.exe -m tv1.demo
```

Nếu Python launcher không tìm thấy 3.12, dùng đường dẫn tuyệt đối của Python 3.12 để tạo venv; không đổi kỳ vọng test. Test không cần Docker, PostgreSQL hoặc mạng trong runtime. `tests/conftest.py` chặn socket trong tiến trình pytest; worker P1 là subprocess host, chưa chứng minh cách ly mạng ở mức OS/container.

`manifest.sha256` chứa SHA-256 của từng tệp trong gói, trừ chính manifest. Trong PowerShell có thể kiểm một tệp bằng `Get-FileHash -Algorithm SHA256 -LiteralPath <path>` rồi so với dòng tương ứng. Không đưa `.venv` hoặc secret vào ZIP.

## Quy ước tích hợp cần TV2/TV3 xác nhận

F03: body đúng 5 trường; `Idempotency-Key` giữ nguyên theo intent, `X-Attempt-ID` mới cho mỗi POST, đều UUIDv4; token opaque lab ở adapter P2, không nằm trong body/P1. 201 mới `PENDING_APPROVAL`, 200 replay. P2 pilot đòi `attempt_id` đúng ở phản hồi 4xx, trong khi OpenAPI dự thảo cho phép null: TV2 cần chốt điểm này.

F06: P2 cần ACK `event_id`/`correlation_id` hợp lệ trước F03; P8 TV2 phải xác nhận ý nghĩa bền vững và ánh xạ attempt/correlation. TV3 giữ D3 và checkpoint riêng. Chỉ cắm HTTPS sau khi hợp đồng, endpoint lab cố định, TLS và quyền đã được xác nhận. Không coi 67 pytest hoặc ví dụ mock là 36 ca hệ thống đã đạt.
'''


REPORT = '''# Báo cáo bàn giao TV1 → TV2 — ATTT-30 G4

## Nguồn và sản phẩm

Gói được tạo từ mã, 5 JSON Schema, OpenAPI, fixtures và tests thực tế của repo TV1 ngày 27/12/2026. Payload F02/F03 và ví dụ response/error F03, event/ACK F06 được sinh bằng code/fixture mock hiện hành, kiểm qua validator tương ứng. `manifest.sha256` ghi hash từng tệp; ZIP chỉ chứa các tệp trong thư mục bàn giao. Không sửa ba DOCX gốc, không phê duyệt D06.

## Bằng chứng kiểm thử

Chạy trực tiếp tại thư mục gói trên Windows với Python {python}: **67/67 pytest offline PASS**, gồm unit {unit}, contract {contract}, mock integration {mock}; 0 failure/error/skip. Lệnh và output trong `evidence/handover_package_pytest.txt`, JUnit ở `evidence/handover_package_pytest.xml`. Demo mock PASS, output ở `evidence/handover_package_demo.txt`. XML trước gói `evidence/G4_2026-12-27_tv1_continuation.xml` được kèm làm đối chiếu. Tất cả là kiểm thử offline/memory mock; 36 mã NV03 và 3 biến thể G3 vẫn `NOT_RUN` trong `TEST_CASE_MATRIX.csv`.

## Trách nhiệm và điểm cần chốt

- TV1: P1 subprocess, P2 schema/policy/intent/audit ACK, duy nhất `create_proposal`. Worker host chưa có cách ly mạng OS/container; SQLite intent store chỉ là pilot tùy chọn.
- TV2: xác nhận F03 201/200/4xx, đặc biệt `attempt_id` lỗi nullable trong OpenAPI dự thảo so với P2 fail closed; maker/IAM, policy/snapshot tin cậy, idempotency P3, F06 ACK bền vững và ánh xạ attempt/correlation. P3–P5/P8 không nằm trong gói TV1.
- TV3: xác nhận biên D3, stop/revoke, checkpoint và runbook; gói không thực thi các module đó.
- Adapter HTTPS sandbox chỉ được nối sau khi TV2/TV3 xác nhận hợp đồng, endpoint lab cố định, TLS/credential lab và quyền. Chưa chạy API/DB/integration thật, chưa nghiệm thu G4/NV02/NV03.

## Rà soát an toàn

Danh sách nguồn được allowlist; không đóng gói `.venv`, `secrets`, `.env`, khóa, database, volume, Docker image, DOCX gốc hoặc dữ liệu thanh toán thật. Ví dụ chỉ dùng HD/NCC và MockAPI/MockAudit. Scanner kiểm tên tệp và mẫu credential trước khi tạo ZIP. Tệp `docs/decision_log.md` giữ D06 ở trạng thái đề xuất.
'''


GROUP_LEAD_UPDATE = '''# Báo cáo ngắn gửi nhóm trưởng — TV1 ATTT-30

TV1 đã đóng gói payload F02/F03, 5 schema JSON, OpenAPI, ví dụ response/error F03 và event/ACK F06, cùng mã P1/P2, fixtures và bộ test để TV2 tiếp nhận. Gói gồm `TEST_CASE_MATRIX.csv`, báo cáo, JUnit XML và manifest SHA-256; có ZIP bàn giao riêng.

Kiểm thử trực tiếp từ thư mục gói trên Windows/Python 3.12: 67/67 pytest offline PASS; demo mock PASS. Đây là unit/contract/mock, không phải kết quả 36 ca NV03. P1 đã tách subprocess; P2 kiểm phản hồi 4xx theo attempt và ghi `SUBMIT_UNKNOWN` khi kết quả sau POST không chắc chắn.

Cần TV2/TV3 chốt F03/F06, maker/IAM, ACK/correlation và endpoint HTTPS sandbox cố định; còn xác minh no-network P1 ở mức container, PostgreSQL 18 khi ACL secrets đạt và kiểm thử hệ thống chính thức. D06 vẫn là đề xuất. G4 đang triển khai, chưa nghiệm thu.
'''


if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in {'prepare', 'test', 'finalize'}:
        raise SystemExit('Usage: python handover/build_tv1_to_tv2.py prepare|test|finalize')
    {'prepare': prepare, 'test': run_tests, 'finalize': finalize}[sys.argv[1]]()
