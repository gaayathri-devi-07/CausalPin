-- Isolated signup store. The Next.js auth role can access only this table.
\getenv auth_password POSTGRES_AUTH_PASSWORD

SELECT (length(:'auth_password') >= 16) AS auth_password_valid \gset
\if :auth_password_valid
\else
  \echo 'ERROR: Set POSTGRES_AUTH_PASSWORD to at least 16 characters.'
  \quit 1
\endif

CREATE TABLE IF NOT EXISTS public.auth_accounts (
  id text PRIMARY KEY,
  name varchar(80) NOT NULL,
  email varchar(254) NOT NULL UNIQUE,
  role varchar(32) NOT NULL DEFAULT 'explorer' CHECK (role = 'explorer'),
  salt char(64) NOT NULL,
  password_hash char(128) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.auth_practice_runs (
  user_id text NOT NULL,
  run_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, run_id)
);
CREATE INDEX IF NOT EXISTS auth_practice_runs_created_idx ON public.auth_practice_runs (user_id, created_at DESC);

SELECT format(
  'CREATE ROLE causalpin_auth WITH LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS',
  :'auth_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'causalpin_auth')
\gexec

GRANT CONNECT ON DATABASE causalpin TO causalpin_auth;
GRANT USAGE ON SCHEMA public TO causalpin_auth;
GRANT SELECT, INSERT ON public.auth_accounts TO causalpin_auth;
GRANT SELECT, INSERT, DELETE ON public.auth_practice_runs TO causalpin_auth;
REVOKE ALL ON public.auth_accounts FROM causalpin_reader;
REVOKE ALL ON public.auth_practice_runs FROM causalpin_reader;
