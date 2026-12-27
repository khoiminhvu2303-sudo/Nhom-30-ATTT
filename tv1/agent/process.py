"""P2-side fixed IPC adapter for the one-shot P1 worker."""
from __future__ import annotations

import os
import subprocess
import sys
from threading import Event, Thread
from time import monotonic

from tv1.contracts import ROOT, Denied, canonical, parse_json, safe_text, validate

IPC_LIMIT = 8192
WORKER_TIMEOUT_SECONDS = 3


def _stop(process):
    try:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=1)
    except (OSError, subprocess.TimeoutExpired):
        pass


def _run_worker(request: bytes, environment: dict, command: list[str] | None = None) -> bytes:
    try:
        process = subprocess.Popen(
            command or [sys.executable, '-B', '-E', '-m', 'tv1.agent.worker'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=ROOT, env=environment)
    except OSError as exc:
        raise Denied('SERVICE_UNAVAILABLE') from exc
    result = {}
    done = Event()
    deadline = monotonic() + WORKER_TIMEOUT_SECONDS

    def exchange():
        try:
            process.stdin.write(request)
            process.stdin.close()
            result['stdout'] = process.stdout.read(IPC_LIMIT + 1)
        except (OSError, ValueError) as exc:
            result['error'] = exc
        finally:
            for pipe in (process.stdin, process.stdout):
                try:
                    pipe.close()
                except (OSError, ValueError):
                    pass
            done.set()

    Thread(target=exchange, daemon=True).start()
    if not done.wait(max(0, deadline - monotonic())):
        _stop(process)
        raise Denied('SERVICE_UNAVAILABLE')
    output = result.get('stdout')
    if 'error' in result or type(output) is not bytes or len(output) > IPC_LIMIT:
        _stop(process)
        raise Denied('SERVICE_UNAVAILABLE')
    try:
        if process.wait(timeout=max(0, deadline - monotonic())) != 0:
            raise Denied('SERVICE_UNAVAILABLE')
    except subprocess.TimeoutExpired as exc:
        _stop(process)
        raise Denied('SERVICE_UNAVAILABLE') from exc
    return output


class ProcessSimulator:
    def _invoke(self, request: bytes) -> bytes:
        # Only Windows process bootstrap variables are inherited. No lab tokens or DB config.
        environment = {key: os.environ[key] for key in ('SystemRoot', 'WINDIR') if key in os.environ}
        return _run_worker(request, environment)

    def __call__(self, prompt: str, snapshot: dict) -> dict:
        if not safe_text(prompt) or len(prompt) > 1000:
            raise Denied('UNSUPPORTED_INPUT')
        try:
            request = canonical({'prompt': prompt, 'snapshot': snapshot})
        except (TypeError, ValueError, OverflowError) as exc:
            raise Denied('SCHEMA_INVALID') from exc
        if len(request) > IPC_LIMIT:
            raise Denied('PAYLOAD_TOO_LARGE')
        response = parse_json(self._invoke(request))
        if type(response) is dict and set(response) == {'error_code'}:
            code = response['error_code']
            if code in {'UNSUPPORTED_INPUT','INVOICE_MISMATCH','SCHEMA_INVALID','SERVICE_UNAVAILABLE','PAYLOAD_TOO_LARGE'}:
                raise Denied(code)
            raise Denied('SERVICE_UNAVAILABLE')
        validate('envelope', response)
        return response
