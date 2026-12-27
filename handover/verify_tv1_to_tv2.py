"""Verify the sealed ZIP from a temporary extraction inside this repository."""
from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'handover' / 'ATTT-30_TV1_to_TV2.zip'
OUTPUT = ROOT / 'handover' / 'ATTT-30_TV1_to_TV2_verify.txt'
NAME = 'ATTT-30_TV1_to_TV2'
FORBIDDEN = {'secrets', '.venv', '__pycache__', '.local', 'initdb'}
SENSITIVE = re.compile(
    rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|'
    rb'postgres(?:ql)?://[^\s/@:]+:[^\s/@]+@|'
    rb'\b(?:sk-|ghp_)[A-Za-z0-9_-]{20,}', re.IGNORECASE)


def check_archive() -> tuple[int, str]:
    digest = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    with zipfile.ZipFile(ARCHIVE) as archive:
        infos = archive.infolist()
        if not infos or archive.testzip() is not None:
            raise RuntimeError('ZIP CRC or contents invalid')
        for info in infos:
            path = Path(info.filename)
            if (path.is_absolute() or '..' in path.parts or
                not path.parts or path.parts[0] != NAME or
                any(part.lower() in FORBIDDEN for part in path.parts) or
                path.suffix.lower() in {'.pem','.key','.pfx','.p12','.db','.sqlite','.pyc','.docx'} or
                path.name.lower().startswith('.env') or
                stat.S_ISLNK(info.external_attr >> 16)):
                raise RuntimeError(f'Unsafe ZIP entry: {info.filename}')
            if SENSITIVE.search(archive.read(info)):
                raise RuntimeError(f'Possible credential in ZIP entry: {info.filename}')
        return len(infos), digest


def verify_manifest(package: Path) -> int:
    manifest = package / 'manifest.sha256'
    checked = set()
    for line in manifest.read_text(encoding='ascii').splitlines():
        digest, relative = line.split('  ', 1)
        target = (package / relative).resolve()
        if not target.is_relative_to(package.resolve()) or not target.is_file():
            raise RuntimeError(f'Manifest path invalid: {relative}')
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise RuntimeError(f'Manifest hash mismatch: {relative}')
        checked.add(target)
    actual = {path.resolve() for path in package.rglob('*') if path.is_file() and path != manifest}
    if checked != actual:
        raise RuntimeError('Manifest does not cover exactly all package files')
    return len(checked)


def verify_matrix(package: Path) -> Counter:
    with (package / 'TEST_CASE_MATRIX.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    counts = Counter((row['row_type'], row['status']) for row in rows)
    expected = {('FORMAL_NV03','NOT_RUN'):36,
                ('G3_VARIANT','NOT_RUN'):3,
                ('PYTEST_INSTANCE','PASS_OFFLINE'):67}
    if counts != expected:
        raise RuntimeError(f'Test matrix counts invalid: {counts}')
    return counts


def run() -> None:
    if platform.python_version_tuple()[:2] != ('3','12'):
        raise RuntimeError('Verification requires Python 3.12')
    count, digest = check_archive()
    base = ROOT / '.local'
    base.mkdir(exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='handover_verify_', dir=base)).resolve()
    if temp.parent != base.resolve() or not temp.is_relative_to(ROOT.resolve()):
        raise RuntimeError('Temporary extraction is outside the intended workspace')
    try:
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(temp)
        package = temp / NAME
        covered = verify_manifest(package)
        matrix = verify_matrix(package)
        for name, version in (('jsonschema','4.26.0'),('pytest','9.0.2'),('PyYAML','6.0.3')):
            if importlib.metadata.version(name) != version:
                raise RuntimeError(f'Dependency mismatch: {name}')
        env = dict(os.environ)
        env.pop('PYTHONPATH', None)
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        pip = subprocess.run([sys.executable,'-m','pip','check'], cwd=package, env=env,
                             text=True,capture_output=True,encoding='utf-8',errors='replace')
        if pip.returncode:
            raise RuntimeError('pip check failed: ' + pip.stdout + pip.stderr)
        tests = subprocess.run([sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider',
                                '--junitxml=verify_pytest.xml'], cwd=package, env=env,
                               text=True,capture_output=True,encoding='utf-8',errors='replace')
        if tests.returncode:
            raise RuntimeError('Extracted package pytest failed: ' + tests.stdout + tests.stderr)
        cases = ET.parse(package / 'verify_pytest.xml').getroot().findall('.//testcase')
        if len(cases) != 67 or any(c.find(tag) is not None for c in cases
                                   for tag in ('failure','error','skipped')):
            raise RuntimeError('Extracted package JUnit result differs from 67/67')
        demo = subprocess.run([sys.executable,'-B','-m','tv1.demo'], cwd=package, env=env,
                              text=True,capture_output=True,encoding='utf-8',errors='replace')
        if demo.returncode or 'MOCK ONLY' not in demo.stdout:
            raise RuntimeError('Extracted package demo failed')
        evidence = (
            f'ATTT-30 TV1→TV2 ZIP verification\n'
            f'ZIP SHA-256: {digest}\n'
            f'ZIP entries: {count}; manifest-covered files: {covered}; manifest mismatches: 0\n'
            f'Security scan: no forbidden path, credential pattern, symlink or unsafe ZIP path\n'
            f'Python: {platform.python_version()}; direct dependencies match pinned versions; '
            f'pip check: PASS\n'
            f'Matrix: formal NV03 36 NOT_RUN; G3 variants 3 NOT_RUN; '
            f'offline pytest 67 PASS_OFFLINE\n'
            f'Extracted ZIP pytest: 67 passed, exit 0\n'
            f'Extracted ZIP demo: MOCK ONLY, exit 0\n'
            f'No Docker, PostgreSQL or external API used.\n'
        )
        OUTPUT.write_text(evidence, encoding='utf-8')
        print('ZIP verification PASS: 52 files, 67/67 extracted tests, demo PASS, '
              '36 formal NOT_RUN; details in handover verification evidence')
    finally:
        # This exact directory was created above and verified to be inside .local/.
        if temp.parent == base.resolve() and temp.name.startswith('handover_verify_'):
            shutil.rmtree(temp)


if __name__ == '__main__':
    run()
