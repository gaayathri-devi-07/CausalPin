"""A real, isolated order pipeline. This process is separate from the investigator."""

from __future__ import annotations

import json
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib import request as urllib_request

import psycopg
from psycopg import sql
from fastapi import FastAPI, HTTPException, Request


app = FastAPI(title="CausalPin Operational Sandbox", docs_url=None, redoc_url=None, openapi_url=None)


def _database_url() -> str:
    value = os.getenv("SANDBOX_DATABASE_URL", "")
    if not value:
        raise RuntimeError("SANDBOX_DATABASE_URL is required.")
    return value


@app.middleware("http")
async def require_operator_token(request: Request, call_next):
    if request.url.path != "/health":
        from fastapi.responses import JSONResponse

        configured = os.getenv("SANDBOX_OPERATOR_TOKEN", "")
        supplied = request.headers.get("x-sandbox-operator-token", "")
        if len(configured) < 32 or not secrets.compare_digest(configured, supplied):
            return JSONResponse({"detail": "Operator access required."}, status_code=401)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "orders-platform"}


@app.post("/reset")
def reset_platform():
    """Operator action, outside the investigation agent, to establish a healthy state."""
    with psycopg.connect(_database_url(), autocommit=True) as connection:
        connection.execute("TRUNCATE public.sandbox_orders RESTART IDENTITY")
        connection.execute("DELETE FROM public.sandbox_rollup")
        connection.execute("UPDATE public.sandbox_config SET amount_column = 'amount_cents' WHERE id = true")
        rows = [((index * 137) % 9000 + 500, ("north", "south", "east", "west")[index % 4]) for index in range(1, 51)]
        with connection.cursor() as cursor:
            cursor.executemany("INSERT INTO public.sandbox_orders (amount_cents, customer_region) VALUES (%s, %s)", rows)
    return {"status": "healthy", "orders": len(rows)}


@app.post("/fault/missing-column")
def introduce_fault():
    """Operator-controlled fault injection; never called by the investigator."""
    with psycopg.connect(_database_url(), autocommit=True) as connection:
        connection.execute("UPDATE public.sandbox_config SET amount_column = 'missing_total_cents' WHERE id = true")
    return {"status": "fault_injected", "fault": "pipeline_source_column_mismatch"}


@app.get("/status")
def platform_status():
    with psycopg.connect(_database_url(), autocommit=True) as connection:
        column = connection.execute("SELECT amount_column FROM public.sandbox_config WHERE id = true").fetchone()
        rollup = connection.execute("SELECT order_count, total_cents, updated_at FROM public.sandbox_rollup WHERE id = true").fetchone()
    return {
        "source_column": column[0] if column else None,
        "rollup": {"order_count": rollup[0], "total_cents": rollup[1], "updated_at": rollup[2].isoformat()} if rollup else None,
    }


def _write_event(connection: psycopg.Connection, *, run_id: str, sequence: int, event_time: datetime, component: str, event: str, state: str, depends_on: list[str], message: str, context: dict | None = None) -> None:
    content = json.dumps({
        "component": component,
        "event": event,
        "state": state,
        "depends_on": depends_on,
        "correlation_id": run_id,
        "message": message[:800],
        **(context or {}),
    }, sort_keys=True)
    connection.execute(
        """INSERT INTO public.incident_evidence
           (evidence_id, service, source_type, source_reference, event_time, content)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (uuid.uuid4(), "orders-platform", "pipeline", f"orders-platform:{run_id}:{sequence}", event_time, content),
    )


def _notify_investigator(signal: dict) -> dict:
    base = os.getenv("BACKEND_INTERNAL_URL", "").rstrip("/")
    token = os.getenv("BACKEND_API_TOKEN", "")
    if not base or len(token) < 32:
        return {"status": "not_configured"}
    body = json.dumps({"mode": "observed", "signal": signal}).encode("utf-8")
    req = urllib_request.Request(
        f"{base}/api/v1/investigations",
        data=body,
        headers={"Content-Type": "application/json", "x-causalpin-token": token},
        method="POST",
    )
    try:
        with urllib_request.urlopen(req, timeout=180) as response:
            return json.load(response)
    except Exception as error:
        return {"status": "notification_failed", "reason": type(error).__name__}


@app.post("/pipeline/run")
def run_pipeline():
    """Execute the actual aggregation and emit observed telemetry on failure."""
    run_id = str(uuid.uuid4())
    started = datetime.now(timezone.utc)
    with psycopg.connect(_database_url(), autocommit=True) as connection:
        column_row = connection.execute("SELECT amount_column FROM public.sandbox_config WHERE id = true").fetchone()
        if not column_row:
            raise HTTPException(status_code=503, detail="Pipeline configuration is unavailable.")
        try:
            query = sql.SQL("SELECT count(*), coalesce(sum({}), 0) FROM public.sandbox_orders").format(sql.Identifier(column_row[0]))
            count, total = connection.execute(query).fetchone()
            connection.execute(
                """INSERT INTO public.sandbox_rollup (id, order_count, total_cents, updated_at)
                   VALUES (true, %s, %s, now()) ON CONFLICT (id)
                   DO UPDATE SET order_count = EXCLUDED.order_count,
                                 total_cents = EXCLUDED.total_cents, updated_at = EXCLUDED.updated_at""",
                (count, total),
            )
            return {"status": "healthy", "run_id": run_id, "order_count": count, "total_cents": total}
        except psycopg.Error as error:
            cause_time = datetime.now(timezone.utc)
            message = str(error).splitlines()[0]
            _write_event(connection, run_id=run_id, sequence=1, event_time=cause_time,
                         component="orders-source", event="aggregation_query_failed", state="error",
                         depends_on=[], message=message,
                         context={"config_ref": "public.sandbox_config.amount_column", "selected_column": column_row[0], "source_table": "public.sandbox_orders"})
            _write_event(connection, run_id=run_id, sequence=2, event_time=datetime.now(timezone.utc),
                         component="order-rollup-pipeline", event="rollup_not_updated", state="error",
                         depends_on=["orders-source"], message="Order aggregation did not publish a new rollup.")
            _write_event(connection, run_id=run_id, sequence=3, event_time=datetime.now(timezone.utc),
                         component="orders-api", event="summary_stale", state="degraded",
                         depends_on=["order-rollup-pipeline", "orders-source"], message="The API still serves the previous rollup.")
    signal = {
        "service": "orders-platform",
        "metric": "data_freshness",
        "symptom": "Scheduled order rollup failed and the API summary is stale",
        "source": "operational_sandbox_alert",
        "window_start": (started - timedelta(seconds=1)).isoformat(),
        "window_end": (datetime.now(timezone.utc) + timedelta(seconds=1)).isoformat(),
        "correlation_id": run_id,
    }
    investigation = _notify_investigator(signal)
    return {"status": "failed", "run_id": run_id, "signal": signal, "investigation": investigation}
