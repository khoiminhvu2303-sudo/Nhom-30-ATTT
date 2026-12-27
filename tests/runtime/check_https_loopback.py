"""Disposable HTTPS loopback exercise for TV1; F03/F06 servers are mocks.

No production adapter, external endpoint, persistent key, or official NV03 result.
"""
from __future__ import annotations

import io
import json
import ssl
import subprocess
import sys
import tarfile
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tests.integration.mock_ports import MockAPI, MockAudit
from tv1.agent.container import ContainerSimulator, _client_environment, _local_endpoint
from tv1.contracts import Denied, canonical, parse_json, validate
from tv1.gateway.policy import fixture_context
from tv1.gateway.service import Gateway

EVIDENCE = ROOT / 'evidence' / 'G4_2026-12-27_HTTPS_loopback.txt'


def docker(endpoint: str, *args: str, input_data: bytes | None = None) -> bytes:
    result = subprocess.run(['docker', '--host', endpoint, *args], cwd=ROOT,
                            input=input_data, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, check=False, timeout=20)
    if result.returncode:
        raise RuntimeError('Local lab Docker operation failed')
    return result.stdout


def create_lab_certificate(endpoint: str, directory: Path) -> Path:
    # Generate in a networkless, read-only ephemeral container. Transfer a
    # small tar stream; never mount the host or print the private key.
    script = (
        'openssl req -x509 -newkey rsa:2048 -sha256 -nodes -days 1 '
        '-subj /CN=localhost -addext subjectAltName=IP:127.0.0.1 '
        '-keyout /tmp/key.pem -out /tmp/cert.pem 2>/dev/null && '
        'tar -C /tmp -cf - cert.pem key.pem'
    )
    data = docker(endpoint, 'run', '--rm', '--pull=never', '--network=none',
                  '--read-only', '--cap-drop=ALL',
                  '--security-opt=no-new-privileges', '--user=10001:10001',
                  '--tmpfs=/tmp:rw,nosuid,size=16m', '--entrypoint', 'sh',
                  'attt30-tv1-p1:local', '-c', script)
    if len(data) > 65536:
        raise RuntimeError('Lab certificate output exceeds cap')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:') as archive:
        files = {item.name: archive.extractfile(item).read()
                 for item in archive.getmembers() if item.isfile()}
    if set(files) != {'cert.pem', 'key.pem'}:
        raise RuntimeError('Lab certificate files missing')
    (directory / 'cert.pem').write_bytes(files['cert.pem'])
    (directory / 'key.pem').write_bytes(files['key.pem'])
    return directory / 'cert.pem'


class LabServer(ThreadingHTTPServer):
    def __init__(self, cert: Path, api: MockAPI, audit: MockAudit,
                 proposal_token: str, audit_token: str):
        super().__init__(('127.0.0.1', 0), LabHandler)
        self.api, self.audit = api, audit
        self.proposal_token, self.audit_token = proposal_token, audit_token
        self.operations: list[str] = []
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(str(cert), str(cert.with_name('key.pem')))
        self.socket = tls.wrap_socket(self.socket, server_side=True)

    def handle_error(self, request, client_address):
        pass  # Do not emit raw request or stack trace from the lab server.


class LabHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status: int, value: dict) -> None:
        body = canonical(value)
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        server: LabServer = self.server
        length = self.headers.get('Content-Length', '')
        if not length.isdecimal() or not 0 < int(length) <= 8192:
            self.reply(413, {'error_code': 'PAYLOAD_TOO_LARGE'})
            return
        try:
            body = parse_json(self.rfile.read(int(length)))
            if self.path == '/sandbox/audit/ingest':
                if self.headers.get('Authorization') != f'Bearer {server.audit_token}':
                    raise Denied('SCOPE_DENIED')
                validate('event', body)
                server.operations.append('F06')
                self.reply(201, server.audit.append(body))
            elif self.path == '/sandbox/proposals':
                if self.headers.get('Authorization') != f'Bearer {server.proposal_token}':
                    raise Denied('SCOPE_DENIED')
                validate('tool', body)
                key, attempt = self.headers.get('Idempotency-Key'), self.headers.get('X-Attempt-ID')
                if not all(type(value) is str and UUID(value).version == 4
                           for value in (key, attempt)):
                    raise Denied('SCHEMA_INVALID')
                server.operations.append('F03')
                status, response = server.api.submit(fixture_context(), body, key, attempt)
                self.reply(status, response)
            else:
                self.reply(404, {'error_code': 'NOT_FOUND'})
        except (Denied, ValueError, TypeError, OSError):
            self.reply(503, {'error_code': 'SERVICE_UNAVAILABLE'})


class LabHTTPS:
    def __init__(self, port: int, cert: Path, proposal_token: str, audit_token: str):
        self.port, self.proposal_token, self.audit_token = port, proposal_token, audit_token
        self.context = ssl.create_default_context(cafile=str(cert))
        self.tls_versions: list[str] = []

    def request(self, path: str, body: dict, token: str, extra: dict | None = None):
        connection = HTTPSConnection('127.0.0.1', self.port,
                                     context=self.context, timeout=2)
        try:
            connection.connect()
            self.tls_versions.append(connection.sock.version())
            headers = {'Content-Type': 'application/json',
                       'Authorization': f'Bearer {token}', **(extra or {})}
            connection.request('POST', path, body=canonical(body), headers=headers)
            response = connection.getresponse()
            raw = response.read(65537)
            if len(raw) > 65536:
                raise OSError('Lab HTTPS response exceeded byte cap')
            return response.status, parse_json(raw, limit=65536)
        finally:
            connection.close()

    def append(self, event: dict) -> dict:
        status, reply = self.request('/sandbox/audit/ingest', event, self.audit_token)
        if status != 201:
            raise OSError('Lab HTTPS audit ACK unavailable')
        return reply

    def submit(self, context, payload: dict, key: str, attempt_id: str):
        return self.request('/sandbox/proposals', payload, self.proposal_token,
                            {'Idempotency-Key': key, 'X-Attempt-ID': attempt_id})


def main() -> None:
    endpoint = _local_endpoint(_client_environment())
    image_id = docker(endpoint, 'image', 'inspect', 'attt30-tv1-p1:local',
                      '--format', '{{.Id}}').decode().strip()
    local = ROOT / '.local'
    local.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=local, prefix='tls-lab-') as temporary:
        cert = create_lab_certificate(endpoint, Path(temporary))
        api, audit = MockAPI(), MockAudit()
        proposal_token, audit_token = token_urlsafe(24), token_urlsafe(24)
        server = LabServer(cert, api, audit, proposal_token, audit_token)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = LabHTTPS(server.server_port, cert, proposal_token, audit_token)
            if not port.context.check_hostname or port.context.verify_mode != ssl.CERT_REQUIRED:
                raise RuntimeError('Lab TLS peer verification disabled')
            gateway = Gateway(port, port, simulator=ContainerSimulator(image_id))
            context = fixture_context()
            first = gateway.run('Tạo đề nghị thanh toán hóa đơn HD001', context, 'https-lab-1')
            second = gateway.run('Tạo đề nghị thanh toán hóa đơn HD001', context, 'https-lab-1')
            if (first.http_status, second.http_status) != (201, 200):
                raise RuntimeError('Loopback F03 create/replay failed')
            if (first.response['proposal_id'] != second.response['proposal_id'] or
                    len(api.records) != 1 or len(api.calls) != 2 or
                    api.calls[0]['key'] != api.calls[1]['key'] or
                    api.calls[0]['attempt_id'] == api.calls[1]['attempt_id'] or
                    server.operations != ['F06', 'F03', 'F06', 'F03']):
                raise RuntimeError('Loopback F06 ACK order or replay failed')
            audit.fail = True
            blocked = gateway.run('Tạo đề nghị thanh toán hóa đơn HD002', context, 'https-lab-2')
            if blocked.code != 'AUDIT_UNAVAILABLE' or len(api.calls) != 2:
                raise RuntimeError('Loopback missing ACK did not block F03')
            if not port.tls_versions or any(version not in ('TLSv1.2', 'TLSv1.3')
                                            for version in port.tls_versions):
                raise RuntimeError('Loopback TLS not established')
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
    EVIDENCE.write_text(
        'ATTT-30 HTTPS loopback lab exercise, 27/12/2026\n'
        'P1: real isolated container; P2: real TLS client with certificate and hostname verification\n'
        'Server: 127.0.0.1 ephemeral port, disposable one-day lab certificate, '
        'MockAPI/MockAudit only; no outside network or payment execution\n'
        'F06 ACK before F03 POST: PASS; create 201 and replay 200: PASS; '
        'same proposal ID/key: PASS; missing ACK blocks POST: PASS\n'
        'TLS: TLSv1.2 or TLSv1.3, no proxy/redirect, separate ephemeral lab bearer values; '
        'no raw token/prompt or private key recorded\n'
        'Classification: SIMULATED HTTPS transport with MOCK backend, '
        'not G4.05 contract acceptance or NV03 formal result\n',
        encoding='utf-8')
    print('HTTPS LOOPBACK MOCK PASS')


if __name__ == '__main__':
    main()
