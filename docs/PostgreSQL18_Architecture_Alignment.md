# ATTT-30 — G4 architecture alignment for PostgreSQL 18

**Status:** Proposed D06 update. The host upgrade was reported by the user; Docker image digest, running server minor version, ACL and database behavior remain unverified in this session.

## Sources and preserved boundaries

G1 V1.1 D06, G2 NV01 V1.0 SP02 and G3 NV02 V1.0 D06 describe PostgreSQL 17 as the lab target. The three original DOCX files remain immutable evidence. This Markdown records the proposed delta to PostgreSQL major 18; it does not silently rewrite G1–G3 or claim group approval.

P1–P8, D1–D3, F01–F08, R01–R05, C01–C10, B01–B06, test IDs and member ownership stay unchanged. TV1 owns P1/P2. TV2 owns P3–P5/P8 and D1/D2. TV3 owns P6/P7, D3 and independent checkpoints. P1 has no database access or credentials. The current TV1 offline pilot does not connect to PostgreSQL.

## Proposed local topology

| Item | ATTT-30 lab setting | Verification state |
|---|---|---|
| Image | Existing `postgres:18`, reusable only after identity and RepoDigest inspection | BLOCKED by Docker API |
| Database/server | Dedicated `attt30_db`; require major 18, record actual minor by SQL | NOT RUN |
| Container/network | `attt30-postgres18` / `attt30-network` | Conflict inventory BLOCKED |
| Storage | Dedicated `attt30_pg18_data` mounted at `/var/lib/postgresql` | Not created in this session |
| Access | `127.0.0.1:5433:5432`, SCRAM password files, separate admin/app roles | Compose syntax only |
| Health | TCP `pg_isready` in container; credential and role checks in Psycopg smoke | Compose syntax only |

The `attt30_app` role and `app` schema in `initdb/10-app-role.sh` support lab smoke testing. They are not a completed D1/D2/D3 permission design. A future TV2/TV3 integration needs reviewed schema ownership, least-privilege roles, migration ordering, backups on a lab copy and rollback procedures. No business migration script exists in the TV1 Starter; no PostgreSQL 17 volume or other project's database may be reused.

## Compatibility and decision gate

1. Recover normal Docker API access and inspect all existing resources. Confirm the local image tag, image ID, repository digest and absence of name/port collisions. Do not pull or upgrade automatically.
2. Verify the `secrets/` ACL has no inherited broad read access. Keep passwords out of Git, logs and reports. If ACL remains broad, stop database startup.
3. Pin the verified digest, start only the ATTT-30 stack, and query `server_version`/`server_version_num` through the dedicated database. Distinguish those server results from any `psql` client or image label.
4. Check Psycopg 3.2.10 connection, authentication failure, application role privileges and synthetic data persistence after restart. Verify SQL and extension compatibility before accepting major 18.
5. TV2/TV3 review their D1–D3 schemas, API/audit/approval contracts and Render compatibility. D06 becomes final only with group approval and recorded evidence.

Until those gates pass, G4 may continue with offline TV1 P1/P2 work. Mock tests do not prove Approval Workflow or Audit Interface behavior, and the 36 formal system cases remain NOT_RUN.
