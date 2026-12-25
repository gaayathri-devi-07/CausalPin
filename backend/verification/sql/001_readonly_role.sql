
-- CausalPin: create a dedicated read-only investigation account.
-- Requires POSTGRES_READER_PASSWORD from the container environment.

\getenv reader_password POSTGRES_READER_PASSWORD

-- Stop initialization if the password is missing or still a placeholder.
SELECT (
    :'reader_password' <> 'CHANGE_ME_READER_PASSWORD'
    AND length(:'reader_password') >= 16
) AS reader_password_valid
\gset

\if :reader_password_valid
    \echo 'Reader password validated.'
\else
    \echo 'ERROR: Set a strong POSTGRES_READER_PASSWORD (at least 16 characters).'
    \quit 1
\endif

-- Create the restricted login role if it does not exist.
SELECT format(
    'CREATE ROLE causalpin_reader WITH LOGIN PASSWORD %L
     NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT
     NOREPLICATION NOBYPASSRLS',
    :'reader_password'
)
WHERE NOT EXISTS (
    SELECT 1 FROM pg_roles
    WHERE rolname = 'causalpin_reader'
)
\gexec

-- Database access.
GRANT CONNECT ON DATABASE causalpin TO causalpin_reader;

-- Remove public schema creation access and grant read-only access.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO causalpin_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO causalpin_reader;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO causalpin_reader;

-- Automatically grant read-only access to future objects
-- created by the application database role.
ALTER DEFAULT PRIVILEGES FOR ROLE causalpin_app IN SCHEMA public
GRANT SELECT ON TABLES TO causalpin_reader;

ALTER DEFAULT PRIVILEGES FOR ROLE causalpin_app IN SCHEMA public
GRANT SELECT ON SEQUENCES TO causalpin_reader;
