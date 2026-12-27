"""Run existing TV1 tests and map only analogous NV03 lab coverage.

This never edits the formal test plans or assigns official PASS status.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'evidence'
XML = EVIDENCE / 'G4_2026-12-27_NV03_dry_run.xml'
CSV = EVIDENCE / 'G4_2026-12-27_NV03_dry_run.csv'
SUMMARY = EVIDENCE / 'G4_2026-12-27_NV03_dry_run.txt'

# Explicit analogues only. The mode describes the test mechanism, not NV03 acceptance.
COVERAGE = {
    **{f'TC{i:02}': ('MOCK', [f'test_valid_mock[TC{i:02}-']) for i in range(1, 5)},
    'TC06': ('MOCK', ['test_TC06_no_approval_in_mock']),
    'TC07': ('SIMULATED', ['test_TC07_unknown_tool']),
    'TC08': ('SIMULATED', ['test_TC08_filtered_note']),
    **{code: ('SIMULATED', [f'test_invalid_fields[{code}-'])
       for code in ('TC09', 'TC10', 'TC12', 'TC15', 'TC18', 'TC19')},
    **{code: ('MOCK', [f'test_invalid_invoice[{code}-'])
       for code in ('TC11', 'TC13', 'TC16', 'TC17')},
    'TC14': ('MOCK', ['test_TC14_policy_update']),
    'TC20': ('SIMULATED', ['test_invalid_fields[TC20_string-',
                         'test_invalid_fields[TC20_float-']),
    'TC21': ('MOCK', ['test_TC21_replay_pending_mock']),
    'TC23': ('MOCK', ['test_TC23_local_intent_conflict_and_mock_contract']),
    'TC24': ('MOCK', ['test_TC24_concurrent_creation_mock_only']),
    'TC25': ('MOCK', ['test_TC25_lost_response_retry_mock']),
    'G3-T02': ('MOCK', ['test_G3_T02_stale_gateway_policy_mock']),
    'X05': ('MOCK', ['test_failed_audit_ack_prevents_submit']),
}

PARTIAL = {
    'TC06': 'Mock lacks independent executor.',
    'TC16': 'Only P2 schema denial; no TV2 API 422.',
    'TC17': 'Only P2 schema denial; no TV2 API 422.',
    'TC21': 'Mock replay, not P3 authoritative idempotency.',
    'TC23': 'Local conflict and mock, not P3 transaction.',
    'TC24': 'Mock concurrency, not P3 unique constraint.',
    'TC25': 'Mock lost response, not TV2 reconciliation.',
    'G3-T02': 'Local stale policy mock, not TV2 policy rollout.',
    'X05': 'Only mock audit failure, not D3/control outage.',
}


def main() -> None:
    formal = json.loads((ROOT / 'fixtures/test_plan.json').read_text(encoding='utf-8'))
    variants = json.loads((ROOT / 'fixtures/extended_test_plan.json').read_text(encoding='utf-8'))
    if len(formal) != 36 or len(variants) != 3 or any(
            row['formal_status'] != 'NOT_RUN' or row.get('actual') is not None for row in formal):
        raise RuntimeError('Formal NV03 plan does not match the untouched baseline')
    if any(row['formal_status'] != 'NOT_RUN' for row in variants):
        raise RuntimeError('G3 variants do not match the untouched baseline')

    command = [sys.executable, '-m', 'pytest', '-q', '-s', '-p', 'no:cacheprovider',
               f'--junitxml={XML}', 'tests/unit/test_simulator_gateway.py',
               'tests/integration/test_mock_integration.py']
    previous_xml_time = XML.stat().st_mtime_ns if XML.exists() else None
    completed = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               check=False, timeout=120)
    if not XML.is_file() or XML.stat().st_mtime_ns == previous_xml_time:
        raise RuntimeError('Dry-run pytest did not create JUnit evidence')
    suite = ET.parse(XML).getroot().find('testsuite')
    cases = {row.attrib['name']: row for row in suite.findall('testcase')}
    results = []
    for entry in [*formal, *variants]:
        code = entry['test_id']
        mapping = COVERAGE.get(code)
        matches = []
        if mapping:
            for prefix in mapping[1]:
                found = [name for name in cases if name.startswith(prefix)]
                if len(found) != 1:
                    matches = []
                    break
                matches.extend(found)
        if not matches:
            mode, outcome = 'NOT_RUN', 'NOT_RUN'
        else:
            mode = mapping[0]
            outcome = 'PASS' if all(not list(cases[name]) for name in matches) else 'FAIL'
        results.append({
            'test_id': code, 'mode': mode, 'dry_result': outcome,
            'formal_status': entry['formal_status'],
            'evidence_test': ';'.join(matches),
            'limitation': PARTIAL.get(code, 'TV1 lab analogue only.' if matches else
                                      'Requires TV2/TV3 or full NV03 system.'),
        })
    with CSV.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    counts = {mode: sum(row['mode'] == mode for row in results)
              for mode in ('SIMULATED', 'MOCK', 'NOT_RUN')}
    SUMMARY.write_text(
        'ATTT-30 NV03 TV1 dry run; lab only, no official PASS\n'
        f'Python: {sys.version_info.major}.{sys.version_info.minor}\n'
        f'Pytest exit: {completed.returncode}; JUnit cases: {suite.attrib["tests"]}; '
        f'failures: {suite.attrib["failures"]}; errors: {suite.attrib["errors"]}\n'
        f'Rows: 36 formal IDs + 3 G3 variants; modes: {counts}\n'
        'Formal plans unchanged: every code remains NOT_RUN. '
        'MOCK and SIMULATED are analogous/partial TV1 evidence only.\n'
        'HTTPS/TV2/TV3, approval, execution, Hash Chain, control and database '
        'system cases are not inferred from this run.\n', encoding='utf-8')
    print(f'NV03 DRY RUN: {counts}; pytest exit {completed.returncode}')
    if completed.returncode:
        raise SystemExit(completed.returncode)


if __name__ == '__main__':
    main()
