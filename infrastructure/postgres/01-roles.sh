#!/bin/sh
set -eu
psql -X -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv owner_password NOCTYRAX_OWNER_PASSWORD
\getenv runtime_password NOCTYRAX_RUNTIME_PASSWORD
\getenv database_name POSTGRES_DB
CREATE ROLE noctyrax_owner LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEROLE NOCREATEDB PASSWORD :'owner_password';
CREATE ROLE noctyrax_runtime LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEROLE NOCREATEDB PASSWORD :'runtime_password';
REVOKE ALL ON DATABASE :"database_name" FROM PUBLIC;
GRANT CONNECT, CREATE ON DATABASE :"database_name" TO noctyrax_owner;
GRANT CONNECT ON DATABASE :"database_name" TO noctyrax_runtime;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO noctyrax_owner;
SQL
