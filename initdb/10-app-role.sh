#!/bin/sh
set -e

app_password="$(cat /run/secrets/app_password)"
case "$app_password" in
  ''|*[!a-zA-Z0-9]*)
    echo 'app_password must be nonempty ASCII alphanumeric text' >&2
    exit 1
    ;;
esac

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
REVOKE ALL ON DATABASE attt30_db FROM PUBLIC;
CREATE ROLE attt30_app LOGIN PASSWORD '$app_password'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
GRANT CONNECT ON DATABASE attt30_db TO attt30_app;
CREATE SCHEMA IF NOT EXISTS app AUTHORIZATION attt30_admin;
GRANT USAGE ON SCHEMA app TO attt30_app;
ALTER DEFAULT PRIVILEGES FOR ROLE attt30_admin IN SCHEMA app
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO attt30_app;
ALTER DEFAULT PRIVILEGES FOR ROLE attt30_admin IN SCHEMA app
  GRANT USAGE, SELECT ON SEQUENCES TO attt30_app;
SQL
