#!/bin/sh
set -eu

: "${POSDZ_APP_USER:?POSDZ_APP_USER must be configured}"
: "${POSDZ_APP_PASSWORD:?POSDZ_APP_PASSWORD must be configured}"

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=app_user="$POSDZ_APP_USER" \
  --set=app_password="$POSDZ_APP_PASSWORD" <<'SQL'
SELECT format(
    'CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS',
    :'app_user',
    :'app_password'
)
WHERE NOT EXISTS (
    SELECT 1 FROM pg_roles WHERE rolname = :'app_user'
)
\gexec
SQL
