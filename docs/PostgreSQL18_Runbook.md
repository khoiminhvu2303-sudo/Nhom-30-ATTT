# ATTT-30 PostgreSQL 18 lab runbook (G4-DB01–05)

This is a separate database stack for an already-upgraded host. Do not run an upgrade or `docker pull` as part of synchronization. `compose.yaml` remains the offline TV1 pilot.
The database contains synthetic lab data only. The G1–G3 DOCX files remain unchanged.

## Preflight gate

From the repository root, use a normal PowerShell session. Stop if any Docker API
command reports access denied; ask the machine owner to open Docker Desktop, confirm
the intended Linux engine/context and arrange normal user access (for example through
the approved `docker-users` membership process), then sign out/in if required. Do not
switch to an elevated workaround or alter Windows security policy.

```powershell
docker info
docker image ls --digests
docker ps -a
docker volume ls
docker network ls
docker ps -a --filter "name=^/attt30-postgres18$"
docker network inspect attt30-network
docker volume inspect attt30_pg18_data
docker image inspect postgres:18 --format '{{json .RepoDigests}}'
netstat -ano -p tcp | Select-String ':5433'
```

`compose.db.yaml` uses `pull_policy: never` so it will not download a new image.
Reuse the local `postgres:18` image only after checking its identity and digest.
The inspect commands may say the named network/volume does not exist; that is the
expected clean state. Stop if the container, network or volume name is already in
use and inspect its owner. Do not remove or rename existing resources. Confirm that
no TCP listener owns port 5433 and that `postgres:18` has a verified repository
digest. Record the digest in the setup report, then pin the `image:` reference to
`postgres:18@sha256:...` before starting. Image ID is not a repository digest.

## Distinguish versions and current evidence

- `psql --version`, if `psql` exists, reports the **client** version. No `psql`
  executable was found in this session's PATH. Psycopg 3.2.10 is a separate
  Python client library, verified by import only.
- `docker image inspect postgres:18` reports the **local image** ID/digest, not
  the version of a live database. Image inventory is BLOCKED while Docker API
  access is denied. An image ID is not a repository digest.
- `db_smoke.py write` connects to **ATTT-30's running server** on loopback,
  prints `server_version` and `server_version_num`, and checks roles. Only that
  successful query can establish the running minor version. No such query has
  succeeded in this session.

Do not infer Docker access or safe secret ACLs from the host's reported PostgreSQL
upgrade. `secrets/` is empty and has inherited broad read access in this session.

## Local setup

`init_secrets.py` generates two independent 256-bit random passwords as local files.
On Windows it checks that the directory ACL is not inherited or broadly readable
and aborts before writing passwords if that check fails. In this Codex session,
ACL changes did not persist, so no secret files remain. Have the machine owner
verify the ACL on the actual host before starting Compose. The script prints no
passwords. Both `secrets/` and `.venv/` are ignored by Git; `secrets/`
is also excluded from the TV1 Docker build context. Keep the directory private and
do not paste its contents into commands, tickets or reports.

```powershell
.\.venv\Scripts\python.exe .\init_secrets.py
docker compose -f compose.db.yaml config --quiet
docker compose -f compose.db.yaml up -d
docker compose -f compose.db.yaml ps
```

The Compose stack uses `127.0.0.1:5433:5432`, container
`attt30-postgres18`, network `attt30-network`, and named volume
`attt30_pg18_data` mounted at `/var/lib/postgresql`. It initializes
`attt30_db`, administrative login `attt30_admin`, and restricted login
`attt30_app`. The app role can connect and use schema `app`, with DML grants on
tables created by the admin role; it cannot create schema objects or manage roles.
The lab stack does not create D1–D3 or TV2/TV3 business tables.

The init script runs **only on an empty database volume**. Changing secret files
later does not rotate existing PostgreSQL passwords. Plan rotation separately.
`pg_isready` checks TCP server readiness only; `db_smoke.py` checks password auth.
No D1–D3 application migration scripts exist in the TV1 Starter; owners TV2/TV3 must
review schema/role migrations before integrated use. Do not mount a PostgreSQL 17
volume or migrate data from unrelated projects.

## DB smoke and persistence

The Python 3.12 project venv uses `requirements-db-smoke.txt` for Psycopg 3.
The smoke script prints the exact server minor version, requires major 18, and checks password rejection, app login and
privileges. It creates one synthetic marker table in schema `app`.

```powershell
.\.venv\Scripts\python.exe .\db_smoke.py write
docker compose -f compose.db.yaml restart postgres
docker compose -f compose.db.yaml ps
.\.venv\Scripts\python.exe .\db_smoke.py read 'marker-from-write'
```

Use the marker UUID printed by `write`; it is synthetic and not a credential.
Capture sanitized command output and actual exit codes in `evidence/`. Run the
49 offline tests separately with:

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

The 49 pytest instances cover unit, contract and in-memory mock integration.
They do not complete the 36 formal NV03 cases or independent TV2/TV3 review.

## Before any Render work

Verify Render's currently offered PostgreSQL major version, extension support,
connection encryption, backup/restore, role model, network exposure and pricing
against official service settings. Verify Psycopg and application SQL against the
selected hosted version with an isolated lab dataset. Map D1/D2 to TV2 and D3 to
TV3 with separate schema/roles and keep checkpoints outside D2 write authority.
The local Compose volume, loopback port and secret files are lab settings, not a
Render deployment recipe. Do not deploy from this runbook.

