"""P2 host adapter that invokes the fixed, isolated P1 image over stdin/stdout.

The trusted host supplies an immutable local image ID. No host directory,
Docker socket, environment variable, port, or network is passed to P1.
"""
from __future__ import annotations

import os
import re
import subprocess
from uuid import uuid4

from tv1.contracts import ROOT, Denied
from .process import ProcessSimulator, _run_worker


_DOCKER_CLIENT_ENV = {
    'SYSTEMROOT', 'WINDIR', 'PATH', 'USERPROFILE', 'APPDATA',
    'LOCALAPPDATA', 'HOMEDRIVE', 'HOMEPATH', 'HOME',
}


def _client_environment() -> dict[str, str]:
    # These values configure the host Docker CLI, never the container.
    return {key: value for key, value in os.environ.items()
            if key.upper() in _DOCKER_CLIENT_ENV}


def _local_endpoint(environment: dict[str, str]) -> str:
    try:
        completed = subprocess.run(
            ['docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}'],
            cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=False, timeout=2)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Denied('SERVICE_UNAVAILABLE') from exc
    endpoint = completed.stdout.decode('utf-8', errors='replace').strip()
    if completed.returncode or not (endpoint.startswith('npipe:////./pipe/') or
                                    endpoint.startswith('unix:///')) or '\n' in endpoint:
        raise Denied('SERVICE_UNAVAILABLE')
    return endpoint


class ContainerSimulator(ProcessSimulator):
    """Opt-in P1 transport for a trusted P2 host with local Docker access."""

    def __init__(self, image_id: str):
        if type(image_id) is not str or re.fullmatch(r'sha256:[0-9a-f]{64}', image_id) is None:
            raise ValueError('P1 requires an immutable local Docker image ID')
        self.image_id = image_id

    def _invoke(self, request: bytes) -> bytes:
        name = f'attt30-p1-{uuid4().hex}'
        environment = _client_environment()
        endpoint = _local_endpoint(environment)
        command = [
            'docker', '--host', endpoint, 'run', '--rm', '--pull=never', '-i', '--name', name,
            '--network=none', '--read-only', '--cap-drop=ALL',
            '--security-opt=no-new-privileges', '--user=10001:10001',
            '--tmpfs=/tmp:rw,noexec,nosuid,size=16m',
            '--memory=128m', '--pids-limit=64', self.image_id,
        ]
        try:
            return _run_worker(request, environment, command)
        except Denied:
            # docker run --rm handles normal exit. Force-remove only this
            # invocation's random name after startup/IPC failure or timeout.
            try:
                subprocess.run(['docker', '--host', endpoint, 'rm', '-f', name], env=environment,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, check=False, timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                pass
            raise
