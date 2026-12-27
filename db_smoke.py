"""Psycopg 3 smoke test using only synthetic data and local secret files.

Run ``python db_smoke.py write``; restart only the ATTT-30 container; then run
``python db_smoke.py read <printed-marker>``.
"""

from pathlib import Path
import sys
from uuid import uuid4

import psycopg


ROOT = Path(__file__).resolve().parent


def connect(user: str, password: str):
    return psycopg.connect(
        host="127.0.0.1",
        port=5433,
        dbname="attt30_db",
        user=user,
        password=password,
        connect_timeout=3,
    )


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in {"write", "read"}:
        print("Usage: python db_smoke.py write | read <marker>")
        return 2
    if sys.argv[1] == "read" and len(sys.argv) != 3:
        print("Usage: python db_smoke.py read <marker>")
        return 2
    print(f"psycopg_version={psycopg.__version__}")
    admin_password = (ROOT / "secrets/admin_password").read_text(encoding="ascii")
    app_password = (ROOT / "secrets/app_password").read_text(encoding="ascii")

    with connect("attt30_admin", admin_password) as admin:
        with admin.cursor() as cur:
            cur.execute("SELECT current_setting('server_version')")
            version = cur.fetchone()[0]
            cur.execute("SELECT current_setting('server_version_num')")
            version_num = int(cur.fetchone()[0])
            print(f"server_version={version}")
            print(f"server_version_num={version_num}")
            assert version_num // 10000 == 18, "Expected PostgreSQL major 18"
            cur.execute(
                "SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
                "rolreplication FROM pg_roles WHERE rolname = 'attt30_app'"
            )
            assert cur.fetchone() == (True, False, False, False, False)
            cur.execute(
                "SELECT has_database_privilege('attt30_app', 'attt30_db', 'CONNECT'), "
                "has_schema_privilege('attt30_app', 'app', 'USAGE'), "
                "has_schema_privilege('attt30_app', 'app', 'CREATE')"
            )
            assert cur.fetchone() == (True, True, False)
            if sys.argv[1] == "write":
                cur.execute(
                    "CREATE TABLE IF NOT EXISTS app.g4_db03_smoke "
                    "(marker uuid PRIMARY KEY)"
                )

    try:
        with connect("attt30_app", app_password + "invalid"):
            pass
    except psycopg.OperationalError:
        print("invalid_password=rejected")
    else:
        raise AssertionError("Invalid password was accepted")

    with connect("attt30_app", app_password) as app:
        with app.cursor() as cur:
            try:
                cur.execute("CREATE TABLE app.g4_db03_forbidden (id integer)")
            except psycopg.errors.InsufficientPrivilege:
                app.rollback()
                print("app_schema_create=denied")
            else:
                app.rollback()
                raise AssertionError("Application role could create a table")
            if sys.argv[1] == "write":
                marker = str(uuid4())
                cur.execute(
                    "INSERT INTO app.g4_db03_smoke (marker) VALUES (%s)", (marker,)
                )
                print(f"persist_marker={marker}")
            else:
                marker = sys.argv[2]
                cur.execute(
                    "SELECT count(*) FROM app.g4_db03_smoke WHERE marker = %s",
                    (marker,),
                )
                assert cur.fetchone()[0] == 1, "Marker missing after restart"
                print("persistence=verified")
    print("app_auth_and_permissions=verified")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, psycopg.Error, AssertionError) as exc:
        print(f"DB_SMOKE_FAILED={type(exc).__name__}", file=sys.stderr)
        raise SystemExit(1)
