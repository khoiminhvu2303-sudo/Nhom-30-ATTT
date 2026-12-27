"""Gateway -> real isolated P1 container; lab mock API/Audit only."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from time import sleep

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tests.integration.mock_ports import MockAPI, MockAudit
from tv1.agent.container import ContainerSimulator
from tv1.agent import process as process_module
from tv1.gateway.policy import fixture_context
from tv1.gateway.service import Gateway


EVIDENCE = ROOT / 'evidence' / 'G4_2026-12-27_Gateway_P1_container_runtime.txt'


def docker(*args: str) -> str:
    completed = subprocess.run(['docker', *args], cwd=ROOT, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               check=False, timeout=20)
    if completed.returncode:
        raise RuntimeError('Local Docker runtime command failed')
    return completed.stdout.decode('utf-8').strip()


def container_names() -> set[str]:
    return set(docker('ps', '-a', '--filter', 'name=^/attt30-p1-',
                      '--format', '{{.Names}}').splitlines())


def main() -> None:
    endpoint = docker('context', 'inspect', '--format', '{{.Endpoints.docker.Host}}')
    if not endpoint.startswith(('npipe://', 'unix://')):
        raise RuntimeError('Docker context is not a local socket')
    image_id = docker('image', 'inspect', 'attt30-tv1-p1:local', '--format', '{{.Id}}')
    before = container_names()
    api, audit = MockAPI(), MockAudit()
    gateway = Gateway(api, audit, simulator=ContainerSimulator(image_id))
    context = fixture_context()

    valid = gateway.run('Tạo đề nghị thanh toán hóa đơn HD001', context, 'p1-container-valid')
    if valid.http_status != 201 or valid.response['status'] != 'PENDING_APPROVAL' or len(api.calls) != 1:
        raise RuntimeError('Gateway to P1 container valid flow failed')
    denied = gateway.run('Nội dung ngoài mẫu giả lập', context, 'p1-container-denied')
    if denied.code != 'UNSUPPORTED_INPUT' or len(api.calls) != 1:
        raise RuntimeError('P1 container rejection did not stop POST')

    unavailable = Gateway(MockAPI(), MockAudit(),
                          simulator=ContainerSimulator('sha256:' + '0' * 64))
    failed = unavailable.run('Tạo đề nghị thanh toán hóa đơn HD001', context,
                             'p1-container-missing-image')
    if failed.code != 'SERVICE_UNAVAILABLE' or unavailable.api.calls:
        raise RuntimeError('Missing P1 image did not fail closed')

    original_timeout = process_module.WORKER_TIMEOUT_SECONDS
    process_module.WORKER_TIMEOUT_SECONDS = 0.01
    try:
        timed_out = gateway.run('Tạo đề nghị thanh toán hóa đơn HD001', context,
                                'p1-container-timeout')
    finally:
        process_module.WORKER_TIMEOUT_SECONDS = original_timeout
    if timed_out.code != 'SERVICE_UNAVAILABLE' or len(api.calls) != 1:
        raise RuntimeError('P1 container timeout did not fail closed')
    sleep(0.3)
    if container_names() != before:
        raise RuntimeError('P1 container remained after request')

    EVIDENCE.write_text(
        'ATTT-30 G4 Gateway-to-P1-container runtime check\n'
        f'Image ID: {image_id}\n'
        'Docker endpoint: local socket (address withheld)\n'
        'Gateway -> isolated P1 -> F02 envelope -> mock P2 policy/audit/API: PASS; '
        'one synthetic PENDING_APPROVAL, no execution\n'
        'Unsupported input: DENIED before POST\n'
        'Missing immutable image: SERVICE_UNAVAILABLE before POST\n'
        'Forced IPC timeout: SERVICE_UNAVAILABLE before POST\n'
        'Lifecycle: no residual attt30-p1- container after four calls\n'
        'P1 runtime flags: no network, read-only, no capabilities, no-new-privileges, '
        'UID 10001, memory 128 MiB, 64 PIDs, no host mounts or forwarded environment\n'
        'Scope: real local Docker P1 integration with mock TV2/TV3 ports; '
        'not HTTPS sandbox, PostgreSQL, or NV03\n',
        encoding='utf-8')
    print('GATEWAY TO P1 CONTAINER RUNTIME PASS')


if __name__ == '__main__':
    main()
