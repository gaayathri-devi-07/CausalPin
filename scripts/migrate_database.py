"""Initialize or verify the CausalPin schema on an existing PostgreSQL database.

Credentials are prompted privately when absent from the environment. No
connection string or password is printed or written to disk.
"""

from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path

import psycopg
from psycopg import sql


ROOT = Path(__file__).resolve().parents[1]
EXPECTED = (
    "auth_accounts",
    "auth_practice_runs",
    "incident_evidence",
    "application_logs",
    "sandbox_orders",
    "sandbox_rollup",
    "sandbox_config",
    "investigation_runs",
    "investigation_decisions",
)


def secret(name: str, prompt: str) -> str:
    value = os.getenv(name) or getpass.getpass(prompt)
    if not value:
        raise SystemExit(f"{name} is required.")
    return value


def role(connection: psycopg.Connection, name: str, password: str) -> None:
    exists = connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone()
    if exists:
        connection.execute(sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(sql.Identifier(name), sql.Literal(password)))
    else:
        connection.execute(
            sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS").format(sql.Identifier(name), sql.Literal(password)),
        )


def verify(connection: psycopg.Connection) -> None:
    rows = connection.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename = ANY(%s)",
        (list(EXPECTED),),
    ).fetchall()
    found = {row[0] for row in rows}
    missing = set(EXPECTED) - found
    if missing:
        raise SystemExit("Missing tables: " + ", ".join(sorted(missing)))
    for name in EXPECTED:
        count = connection.execute(sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(name))).fetchone()[0]
        print(f"{name}: OK ({count} rows)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Check tables and counts without changing the schema")
    args = parser.parse_args()
    database_url = secret("DATABASE_URL", "Render External Database URL: ")
    with psycopg.connect(database_url, connect_timeout=15) as connection:
        if not args.verify:
            reader_password = secret("POSTGRES_READER_PASSWORD", "New/existing reader role password (16+ chars): ")
            auth_password = secret("POSTGRES_AUTH_PASSWORD", "New/existing auth role password (16+ chars): ")
            if len(reader_password) < 16 or len(auth_password) < 16:
                raise SystemExit("Role passwords must be at least 16 characters.")
            role(connection, "causalpin_reader", reader_password)
            role(connection, "causalpin_auth", auth_password)
            database_name = connection.execute("SELECT current_database()").fetchone()[0]
            for role_name in ("causalpin_reader", "causalpin_auth"):
                connection.execute(
                    sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(database_name), sql.Identifier(role_name))
                )
                connection.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role_name)))
            connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
            connection.execute("""CREATE TABLE IF NOT EXISTS public.auth_accounts (
                id text PRIMARY KEY,
                name varchar(80) NOT NULL,
                email varchar(254) NOT NULL UNIQUE,
                role varchar(32) NOT NULL DEFAULT 'explorer' CHECK (role = 'explorer'),
                salt char(64) NOT NULL,
                password_hash char(128) NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now())""")
            connection.execute("""CREATE TABLE IF NOT EXISTS public.auth_practice_runs (
                user_id text NOT NULL,
                run_id uuid NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now(),
                PRIMARY KEY (user_id, run_id))""")
            connection.execute("CREATE INDEX IF NOT EXISTS auth_practice_runs_created_idx ON public.auth_practice_runs (user_id, created_at DESC)")
            for filename in ("002_evidence_schema.sql", "003_demo_platform.sql", "004_investigation_store.sql"):
                connection.execute((ROOT / "backend" / "verification" / "sql" / filename).read_text(encoding="utf-8"))
            connection.execute("GRANT SELECT, INSERT ON public.auth_accounts TO causalpin_auth")
            connection.execute("GRANT SELECT, INSERT, DELETE ON public.auth_practice_runs TO causalpin_auth")
            connection.execute("GRANT SELECT ON public.incident_evidence, public.application_logs, public.sandbox_orders, public.sandbox_rollup, public.sandbox_config TO causalpin_reader")
            connection.execute("REVOKE ALL ON public.auth_accounts, public.auth_practice_runs, public.investigation_runs, public.investigation_decisions FROM causalpin_reader")
            connection.execute("REVOKE ALL ON public.incident_evidence, public.application_logs, public.investigation_runs, public.investigation_decisions FROM causalpin_auth")
            connection.commit()
        verify(connection)


if __name__ == "__main__":
    main()
