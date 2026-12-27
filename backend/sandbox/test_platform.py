"""Exercise the operational failure and the investigator's read-only boundary."""

from __future__ import annotations

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.sandbox import app as platform


@pytest.mark.skipif(not os.getenv("SANDBOX_DATABASE_URL"), reason="operational PostgreSQL is unavailable")
def test_real_query_failure_emits_correlated_evidence_for_read_only_agent(monkeypatch):
    token = os.environ["SANDBOX_OPERATOR_TOKEN"]
    monkeypatch.setattr(platform, "_notify_investigator", lambda signal: {"status": "captured", "signal": signal})
    client = TestClient(platform.app)
    headers = {"x-sandbox-operator-token": token}

    assert client.post("/reset", headers=headers).status_code == 200
    healthy = client.post("/pipeline/run", headers=headers).json()
    assert healthy["status"] == "healthy"
    assert healthy["order_count"] == 50
    assert client.post("/fault/missing-column", headers=headers).status_code == 200

    failed = client.post("/pipeline/run", headers=headers).json()
    assert failed["status"] == "failed"
    assert failed["investigation"]["status"] == "captured"
    assert failed["signal"]["correlation_id"] == failed["run_id"]

    with psycopg.connect(os.environ["DATABASE_READONLY_URL"]) as connection:
        records = connection.execute(
            "SELECT content FROM public.incident_evidence WHERE source_reference LIKE %s ORDER BY event_time",
            (f"orders-platform:{failed['run_id']}:%",),
        ).fetchall()
        assert len(records) == 3
        assert "aggregation_query_failed" in records[0][0]
        assert "rollup_not_updated" in records[1][0]
        with pytest.raises(psycopg.Error):
            connection.execute("UPDATE public.sandbox_config SET amount_column = 'amount_cents'")
