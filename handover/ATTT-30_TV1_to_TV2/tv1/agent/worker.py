"""One-shot P1 IPC worker. Reads only a filtered snapshot and a sample prompt."""
from __future__ import annotations

import sys

from tv1.agent.simulator import propose
from tv1.contracts import Denied, canonical, parse_json


def main() -> None:
    try:
        request = parse_json(sys.stdin.buffer.read(8193))
        if type(request) is not dict or set(request) != {'prompt', 'snapshot'}:
            raise Denied('SCHEMA_INVALID')
        response = propose(request['prompt'], request['snapshot'])
    except Denied as exc:
        response = {'error_code': exc.code}
    except Exception:
        response = {'error_code': 'SERVICE_UNAVAILABLE'}
    sys.stdout.buffer.write(canonical(response))


if __name__ == '__main__':
    main()
