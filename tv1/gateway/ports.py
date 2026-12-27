"""Fixed operations only: no general URL or arbitrary tool invocation."""
from typing import Protocol

class SandboxPort(Protocol):
    def submit(self, context, payload: dict, key: str, attempt_id: str) -> tuple[int, dict]: ...

class TelemetryPort(Protocol):
    def append(self, event: dict) -> dict: ...
