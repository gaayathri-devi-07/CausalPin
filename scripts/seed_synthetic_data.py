"""Seed a reproducible, explicitly synthetic operational evaluation dataset.

Run with DATABASE_URL (database owner connection) and --apply. Optional --publish
uses BACKEND_INTERNAL_URL and BACKEND_API_TOKEN to investigate the seeded source
events in observed mode. --judge-email links those generated cases to the
configured judge explorer; it does not grant access to real operational cases.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

import psycopg


VERSION = "synthetic-round2-v2"
START = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)
NAMESPACE = uuid.UUID("c4e5f84b-bc4b-492c-9987-8fb600c2dc2f")


@dataclass(frozen=True)
class Incident:
    slug: str
    service: str
    metric: str
    symptom: str
    started: datetime
    # source_type, component, event, state, dependencies, message, metrics
    events: tuple[tuple[str, str, str, str, tuple[str, ...], str, dict], ...]

    @property
    def correlation_id(self) -> str:
        return f"syn-r2-{self.slug}"

    def signal(self) -> dict:
        return {
            "service": self.service,
            "metric": self.metric,
            "symptom": self.symptom,
            "scenario": self.slug,
            "source": "synthetic_operational_dataset",
            "data_origin": "synthetic",
            "dataset_version": VERSION,
            "correlation_id": self.correlation_id,
            "window_start": (self.started - timedelta(seconds=2)).isoformat(),
            "window_end": (self.started + timedelta(minutes=4)).isoformat(),
        }


def incidents(sqlstate: str) -> tuple[Incident, ...]:
    def at(day: int, hour: int) -> datetime:
        return START + timedelta(days=day, hours=hour)

    return (
        Incident(
            "schema-drift", "order-analytics", "rollup_freshness",
            "Order summary rollup stale after a source-column change; SQL aggregation fails",
            at(10, 8),
            (
                ("database", "orders-config", "source_column_changed", "degraded", (),
                 "Synthetic operator configured the aggregation to read net_amount_cents instead of amount_cents.",
                 {"configured_column": "net_amount_cents", "actual_column": "amount_cents"}),
                ("database", "orders-query", "aggregation_query_failed", "error", ("orders-config",),
                 "An executed PostgreSQL aggregation failed because the configured column does not exist.",
                 {"sqlstate": sqlstate, "query_family": "order_rollup"}),
                ("pipeline", "rollup-worker", "publish_skipped", "error", ("orders-query",),
                 "The hourly order summary was not published after the failed query.",
                 {"lag_minutes": 61, "expected_interval_minutes": 60}),
                ("pipeline", "summary-publisher", "publish_window_missed", "degraded", ("rollup-worker",),
                 "No replacement aggregate was available at the scheduled publish boundary.",
                 {"publish_window_minutes": 60, "last_successful_window_age_minutes": 121}),
                ("application", "merchant-dashboard", "summary_stale", "degraded", ("summary-publisher",),
                 "The order dashboard showed the previous hour's aggregate.",
                 {"stale_minutes": 61, "affected_regions": 5}),
            ),
        ),
        Incident(
            "carrier-quota", "shipment-visibility", "tracking_latency",
            "Carrier tracking API returned 429 and tracking updates accumulated in a retry queue",
            at(11, 14),
            (
                ("application", "carrier-adapter", "quota_threshold_reached", "degraded", (),
                 "Synthetic carrier API quota reached during an evening tracking burst.",
                 {"http_status": 429, "requests_per_minute": 1198, "quota_per_minute": 1000}),
                ("application", "tracking-worker", "retry_budget_exhausted", "error", ("carrier-adapter",),
                 "Retry-After responses exceeded the worker's short retry budget.",
                 {"http_status": 429, "retry_after_seconds": 60, "retry_queue_depth": 1842}),
                ("pipeline", "tracking-projection", "projection_lagging", "degraded", ("tracking-worker",),
                 "Shipment status projection fell behind the event stream.",
                 {"consumer_lag_seconds": 780, "pending_updates": 1842}),
                ("application", "shipment-portal", "tracking_status_stale", "degraded", ("tracking-worker", "carrier-adapter"),
                 "Synthetic customers would see delayed tracking status.",
                 {"p95_status_age_seconds": 780, "affected_shipments": 612}),
            ),
        ),
        Incident(
            "coldchain-gap", "coldchain-monitor", "temperature_telemetry_freshness",
            "Cold-chain telemetry gateway missed uploads and alert evaluation became stale",
            at(12, 5),
            (
                ("infrastructure", "reefer-gateway", "uplink_loss", "error", (),
                 "Synthetic gateway lost its uplink during a refrigerated route segment.",
                 {"last_seen_seconds": 840, "expected_upload_seconds": 60}),
                ("infrastructure", "sensor-ingest", "telemetry_gap", "degraded", ("reefer-gateway",),
                 "No new signed temperature reading reached the ingestion endpoint.",
                 {"missing_readings": 14, "expected_upload_seconds": 60}),
                ("pipeline", "excursion-evaluator", "evaluation_deferred", "degraded", ("sensor-ingest",),
                 "The excursion evaluator withheld a normal-status conclusion because readings were missing.",
                 {"freshness_threshold_seconds": 180, "last_seen_seconds": 840}),
                ("pipeline", "case-review-queue", "manual_review_queued", "degraded", ("excursion-evaluator",),
                 "Shipment entered the manual-review queue because telemetry was incomplete.",
                 {"review_queue_depth": 1, "temperature_excursion_confirmed": False}),
                ("application", "operations-console", "manual_review_required", "degraded", ("case-review-queue",),
                 "Operations console flagged the shipment for manual temperature review.",
                 {"affected_shipments": 1, "temperature_excursion_confirmed": False}),
            ),
        ),
        Incident(
            "partial-telemetry", "inventory-sync", "inventory_freshness",
            "Inventory sync stopped reporting; downstream status is unknown because telemetry is missing",
            at(13, 9),
            (
                ("pipeline", "inventory-ingest", "heartbeat_missing", "degraded", (),
                 "The synthetic ingestion heartbeat was missing; no downstream event was captured.",
                 {"last_heartbeat_seconds": 960, "expected_heartbeat_seconds": 120}),
            ),
        ),
    )


def orders() -> list[tuple[int, str, datetime]]:
    rng = random.Random(27012027)
    regions = ("north", "south", "east", "west", "central")
    rows = []
    for index in range(2400):
        day = rng.randrange(14)
        hour = min(23, max(0, round(rng.gauss(14 if index % 3 else 10, 4))))
        stamp = START + timedelta(days=day, hours=hour, minutes=rng.randrange(60), seconds=rng.randrange(60))
        amount = min(180000, max(250, round(rng.lognormvariate(8.0, 0.68))))
        rows.append((amount, regions[rng.randrange(len(regions))], stamp))
    return rows


def seed(connection: psycopg.Connection) -> tuple[Incident, ...]:
    generated_orders = orders()
    expected_stats = (
        len(generated_orders),
        sum(row[0] for row in generated_orders),
        min(row[2] for row in generated_orders),
        max(row[2] for row in generated_orders),
    )
    with connection.cursor() as cursor:
        existing = cursor.execute(
            "SELECT count(*), coalesce(sum(amount_cents), 0), min(created_at), max(created_at) FROM public.sandbox_orders"
        ).fetchone()
        if existing[0] == 0:
            with cursor.copy(
                "COPY public.sandbox_orders (amount_cents, customer_region, created_at) FROM STDIN"
            ) as copy:
                for row in generated_orders:
                    copy.write_row(row)
            cursor.execute(
                """INSERT INTO public.sandbox_rollup (id, order_count, total_cents, updated_at)
                   SELECT true, count(*), coalesce(sum(amount_cents), 0), max(created_at)
                   FROM public.sandbox_orders
                   ON CONFLICT (id) DO UPDATE SET order_count = EXCLUDED.order_count,
                   total_cents = EXCLUDED.total_cents, updated_at = EXCLUDED.updated_at"""
            )
        elif existing != expected_stats:
            raise RuntimeError("Sandbox already contains a different order set; refusing to overwrite it.")

    connection.commit()

    # Execute the fault against the seeded schema. The failed query does not
    # modify the sandbox; its SQLSTATE is recorded as source evidence.
    try:
        connection.execute("SELECT sum(net_amount_cents) FROM public.sandbox_orders")
    except psycopg.errors.UndefinedColumn as error:
        sqlstate = error.sqlstate
        connection.rollback()
    else:
        raise RuntimeError("The synthetic schema-drift fault did not reproduce.")

    cases = incidents(sqlstate)
    with connection.cursor() as cursor:
        for case in cases:
            for sequence, (source_type, component, event, state, depends_on, message, metrics) in enumerate(case.events, 1):
                reference = f"{VERSION}:{case.correlation_id}:{sequence:02d}"
                stamp = case.started + timedelta(seconds=sequence * 28)
                content = json.dumps({
                    "data_origin": "synthetic", "dataset_version": VERSION,
                    "component": component, "event": event, "state": state,
                    "depends_on": depends_on, "correlation_id": case.correlation_id,
                    "message": message, "metrics": metrics,
                }, sort_keys=True)
                cursor.execute(
                    """INSERT INTO public.incident_evidence
                       (evidence_id, service, source_type, source_reference, event_time, content)
                       VALUES (%s, %s, %s, %s, %s, %s)
                       ON CONFLICT (source_reference) DO NOTHING""",
                    (uuid.uuid5(NAMESPACE, reference), case.service, source_type, reference, stamp, content),
                )
                cursor.execute(
                    """INSERT INTO public.application_logs
                       (incident_id, source_type, source_reference, event_time, content, severity)
                       SELECT %s, %s, %s, %s, %s, %s
                       WHERE NOT EXISTS (SELECT 1 FROM public.application_logs WHERE source_reference = %s)""",
                    (case.correlation_id, source_type, reference, stamp, content,
                     "ERROR" if state == "error" else "WARN", reference),
                )
    connection.commit()
    return cases


def publish(cases: tuple[Incident, ...], connection: psycopg.Connection, judge_email: str | None) -> None:
    base = os.environ["BACKEND_INTERNAL_URL"].rstrip("/")
    token = os.environ["BACKEND_API_TOKEN"]
    if len(token) < 32 or not base.startswith("https://"):
        raise RuntimeError("A HTTPS backend and a strong backend token are required.")
    judge_id = hashlib.sha256(judge_email.strip().lower().encode()).hexdigest()[:24] if judge_email else None
    for case in cases:
        existing = connection.execute(
            """SELECT run_id FROM public.investigation_runs
               WHERE detail->'incident'->>'dataset_version' = %s
                 AND detail->'incident'->>'correlation_id' = %s
               ORDER BY created_at DESC LIMIT 1""",
            (VERSION, case.correlation_id),
        ).fetchone()
        if existing:
            run_id = str(existing[0])
            status = "existing"
        else:
            request = Request(
                f"{base}/api/v1/investigations",
                data=json.dumps({"mode": "observed", "signal": case.signal()}).encode(),
                headers={"Content-Type": "application/json", "x-causalpin-token": token},
                method="POST",
            )
            with urlopen(request, timeout=180) as response:
                result = json.load(response)
            run_id = result["run_id"]
            status = result["status"]
        if judge_id:
            connection.execute(
                "INSERT INTO public.auth_practice_runs (user_id, run_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (judge_id, run_id),
            )
            connection.commit()
        print(f"{case.slug}: {status}; run_id={run_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write the synthetic dataset to the configured database")
    parser.add_argument("--publish", action="store_true", help="Create signed observed investigations through the backend")
    parser.add_argument("--judge-email", help="Link published synthetic cases to this judge explorer")
    args = parser.parse_args()
    if args.publish and not args.apply:
        parser.error("--publish requires --apply")
    if args.judge_email and not args.publish:
        parser.error("--judge-email requires --publish")
    if not args.apply:
        print(f"Plan: {len(orders())} synthetic orders, {sum(len(c.events) for c in incidents('42703'))} source events, 4 incident signals")
        return
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=15) as connection:
        cases = seed(connection)
        print(f"Seeded {VERSION}: 2400 synthetic orders and {sum(len(c.events) for c in cases)} source events")
        if args.publish:
            publish(cases, connection, args.judge_email)


if __name__ == "__main__":
    main()
