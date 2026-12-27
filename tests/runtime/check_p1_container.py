"""Real Docker runtime check for the P1-only image; not part of offline pytest."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tv1.agent.simulator import propose
from tv1.contracts import canonical, parse_json
from tv1.gateway.policy import filtered_snapshot, fixture_context
from tv1.contracts import load_file


IMAGE = 'attt30-tv1-p1:local'
EVIDENCE = ROOT / 'evidence' / 'G4_2026-12-27_P1_runtime.txt'
COMMON = ['docker', 'run', '--rm', '--network=none', '--read-only',
          '--cap-drop=ALL', '--security-opt=no-new-privileges',
          '--tmpfs', '/tmp:rw,noexec,nosuid,size=16m', '--user', '10001:10001']
PROBE = r'''
import json, os, socket, sys
try:
    socket.create_connection(('192.0.2.1', 9), 0.2)
    outbound_blocked = False
except OSError:
    outbound_blocked = True
try:
    with open('/p1/.write_probe', 'xb') as stream:
        stream.write(b'x')
    os.unlink('/p1/.write_probe')
    read_only = False
except OSError:
    read_only = True
status = dict(line.split(':',1) for line in open('/proc/self/status') if ':' in line)
result = {
    'python_major_minor': list(sys.version_info[:2]),
    'uid': os.geteuid(),
    'interfaces': [name for _, name in socket.if_nameindex()],
    'outbound_blocked': outbound_blocked,
    'read_only': read_only,
    'has_gateway': os.path.exists('/p1/tv1/gateway'),
    'has_fixtures': os.path.exists('/p1/fixtures'),
    'has_secrets': os.path.exists('/p1/secrets'),
    'sensitive_env_keys': any(any(word in key.upper() for word in
        ('TOKEN','SECRET','PASSWORD','DATABASE','POSTGRES')) for key in os.environ),
    'cap_eff_zero': int(status['CapEff'].strip(), 16) == 0,
    'no_new_privs': status['NoNewPrivs'].strip() == '1',
}
print(json.dumps(result, sort_keys=True))
'''


def run_command(args: list[str], data: bytes | None = None) -> bytes:
    completed = subprocess.run(args, input=data, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, cwd=ROOT, check=False, timeout=20)
    if completed.returncode != 0:
        raise RuntimeError(f'Docker runtime check failed with exit {completed.returncode}')
    return completed.stdout


def main() -> None:
    context = fixture_context()
    snapshot = filtered_snapshot(context, load_file('fixtures/invoices.json'))
    prompt = 'Tạo đề nghị thanh toán hóa đơn HD001'
    request = canonical({'prompt': prompt, 'snapshot': {'HD001': snapshot['HD001']}})
    response = parse_json(run_command(COMMON + ['-i', IMAGE], request))
    if response != propose(prompt, {'HD001': snapshot['HD001']}):
        raise RuntimeError('Container P1 envelope differs from deterministic parser')
    forbidden_request = canonical({'prompt': prompt, 'snapshot': {'HD001': snapshot['HD001']},
                                   'token': 'lab-placeholder'})
    forbidden_response = parse_json(run_command(COMMON + ['-i', IMAGE], forbidden_request))
    if forbidden_response != {'error_code': 'SCHEMA_INVALID'}:
        raise RuntimeError('Container P1 accepted forbidden IPC metadata')
    probe_raw = run_command(COMMON + ['--entrypoint', 'python', IMAGE, '-c', PROBE])
    probe = json.loads(probe_raw)
    expected = {
        'python_major_minor': [3, 12],
        'uid': 10001, 'interfaces': ['lo'], 'outbound_blocked': True,
        'read_only': True, 'has_gateway': False, 'has_fixtures': False,
        'has_secrets': False, 'sensitive_env_keys': False,
        'cap_eff_zero': True, 'no_new_privs': True,
    }
    if probe != expected:
        raise RuntimeError('P1 container isolation invariant failed')
    evidence = (
        'ATTT-30 G4 P1-only container runtime check\n'
        'Image: attt30-tv1-p1:local, base python:3.12-slim '
        'sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76\n'
        'Python runtime: 3.12\n'
        'Runtime: --network=none --read-only --cap-drop=ALL '
        '--security-opt=no-new-privileges --user=10001:10001; no host mounts\n'
        'IPC: filtered fixture snapshot to create_proposal envelope PASS; '
        'extra token metadata rejected\n'
        'Network interfaces: loopback only; outbound TEST-NET-1 connection blocked\n'
        'Filesystem: read-only; gateway/fixtures/secrets absent in P1 image\n'
        'Privileges: UID 10001, CapEff=0, NoNewPrivs=1; sensitive env keys absent\n'
        'Scope: local Docker pilot only; not TV2/TV3 HTTPS integration or NV03\n'
    )
    EVIDENCE.write_text(evidence, encoding='utf-8')
    print('P1 CONTAINER RUNTIME PASS')


if __name__ == '__main__':
    main()
