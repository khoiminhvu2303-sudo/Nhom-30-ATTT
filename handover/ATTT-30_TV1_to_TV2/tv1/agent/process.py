"""P2-side fixed IPC adapter for the one-shot P1 worker."""
from __future__ import annotations

import os
import subprocess
import sys

from tv1.contracts import ROOT, Denied, canonical, parse_json, safe_text, validate


class ProcessSimulator:
    def __call__(self, prompt: str, snapshot: dict) -> dict:
        if not safe_text(prompt) or len(prompt) > 1000:
            raise Denied('UNSUPPORTED_INPUT')
        request = canonical({'prompt': prompt, 'snapshot': snapshot})
        if len(request) > 8192:
            raise Denied('PAYLOAD_TOO_LARGE')
        # Only Windows process bootstrap variables are inherited. No lab tokens or DB config.
        environment = {key: os.environ[key] for key in ('SystemRoot', 'WINDIR') if key in os.environ}
        try:
            worker = subprocess.run(
                [sys.executable, '-B', '-E', '-m', 'tv1.agent.worker'],
                input=request, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                cwd=ROOT, env=environment, timeout=3, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Denied('SERVICE_UNAVAILABLE') from exc
        if worker.returncode != 0:
            raise Denied('SERVICE_UNAVAILABLE')
        response = parse_json(worker.stdout)
        if type(response) is dict and set(response) == {'error_code'}:
            code = response['error_code']
            if code in {'UNSUPPORTED_INPUT','INVOICE_MISMATCH','SCHEMA_INVALID','SERVICE_UNAVAILABLE','PAYLOAD_TOO_LARGE'}:
                raise Denied(code)
            raise Denied('SERVICE_UNAVAILABLE')
        validate('envelope', response)
        return response
