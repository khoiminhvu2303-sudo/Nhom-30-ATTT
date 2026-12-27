"""Trusted offline intent/key storage. No P1 access, credentials or network."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from threading import Lock
from uuid import uuid4

from tv1.contracts import Denied


class MemoryIntentStore:
    """Test default; use SqliteIntentStore for restart-safe pilot runs."""

    def __init__(self):
        self._rows = {}
        self._lock = Lock()

    def bind(self, maker: str, intent: str, fingerprint: str) -> str:
        with self._lock:
            row = self._rows.get((maker, intent))
            if row is None:
                row = [str(uuid4()), fingerprint, 0, False]
                self._rows[maker, intent] = row
            if row[1] != fingerprint:
                raise Denied('IDEMPOTENCY_CONFLICT')
            return row[0]

    def may_submit(self, maker: str, intent: str) -> bool:
        with self._lock:
            row = self._rows[maker, intent]
            return row[3] or row[2] < 2

    def claim(self, maker: str, intent: str) -> bool:
        with self._lock:
            row = self._rows[maker, intent]
            if not row[3] and row[2] >= 2:
                return False
            row[2] += 1
            return True

    def accepted(self, maker: str, intent: str) -> None:
        with self._lock:
            self._rows[maker, intent][3] = True


class SqliteIntentStore:
    """Durable lab adapter store. The trusted host supplies a local repo path."""

    def __init__(self, path: Path):
        self._lock = Lock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.execute('PRAGMA busy_timeout=5000')
        self._db.execute('''CREATE TABLE IF NOT EXISTS intents (
            maker TEXT NOT NULL, intent TEXT NOT NULL, key TEXT NOT NULL,
            fingerprint TEXT NOT NULL, posts INTEGER NOT NULL DEFAULT 0,
            resolved INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (maker, intent))''')

    def _transaction(self, operation):
        with self._lock:
            self._db.execute('BEGIN IMMEDIATE')
            try:
                result = operation()
                self._db.execute('COMMIT')
                return result
            except BaseException:
                self._db.execute('ROLLBACK')
                raise

    def bind(self, maker: str, intent: str, fingerprint: str) -> str:
        def operation():
            row = self._db.execute(
                'SELECT key, fingerprint FROM intents WHERE maker=? AND intent=?',
                (maker, intent)).fetchone()
            if row is None:
                row = (str(uuid4()), fingerprint)
                self._db.execute(
                    'INSERT INTO intents (maker, intent, key, fingerprint) VALUES (?,?,?,?)',
                    (maker, intent, *row))
            if row[1] != fingerprint:
                raise Denied('IDEMPOTENCY_CONFLICT')
            return row[0]
        return self._transaction(operation)

    def may_submit(self, maker: str, intent: str) -> bool:
        with self._lock:
            row = self._db.execute(
                'SELECT posts, resolved FROM intents WHERE maker=? AND intent=?',
                (maker, intent)).fetchone()
            return row is not None and (bool(row[1]) or row[0] < 2)

    def claim(self, maker: str, intent: str) -> bool:
        def operation():
            cursor = self._db.execute('''UPDATE intents SET posts=posts+1
                WHERE maker=? AND intent=? AND (resolved=1 OR posts<2)''', (maker, intent))
            return cursor.rowcount == 1
        return self._transaction(operation)

    def accepted(self, maker: str, intent: str) -> None:
        def operation():
            cursor = self._db.execute('UPDATE intents SET resolved=1 WHERE maker=? AND intent=?',
                                      (maker, intent))
            if cursor.rowcount != 1:
                raise Denied('SERVICE_UNAVAILABLE')
        self._transaction(operation)

    def close(self) -> None:
        with self._lock:
            self._db.close()
