"""The deployed store must survive a new store instance and keep decisions terminal."""

from __future__ import annotations

import os
from uuid import uuid4

import psycopg
import pytest

from backend.api.approval import build_approval_package
from backend.api.postgres_store import PostgresRunStore


@pytest.mark.skipif(not os.getenv("SANDBOX_DATABASE_URL"), reason="PostgreSQL is unavailable")
def test_durable_case_and_terminal_decision():
    database_url = os.environ["SANDBOX_DATABASE_URL"]
    run_id = str(uuid4())
    detail = {
        "run_id": run_id,
        "status": "DIAGNOSED",
        "service": "test-service",
        "summary": "Test evidence unavailable",
        "incident": {"service": "test-service"},
        "evidence": [{"evidence_id": "evidence-1"}],
        "root_causes": [{
            "claim_id": "claim-1",
            "failure_class": "api_failure",
            "from_node": "dependency",
            "to_node": "test-service",
            "hypothesis": "Dependency failed first",
            "evidence_ids": ["evidence-1"],
        }],
        "usage": {"exact_mode": "replay"},
    }
    detail["approval_package"] = build_approval_package(detail)
    try:
        PostgresRunStore(database_url).save(run_id, detail)
        restarted = PostgresRunStore(database_url)
        assert restarted.get(run_id)["summary"] == detail["summary"]
        assert any(item["run_id"] == run_id for item in restarted.list())
        assert detail["approval_package"]["approval"]["status"] == "AWAITING_REVIEW"
        package = restarted.decide_approval(run_id, "reject", "reviewer-1", "Reviewer", "qa_reviewer", "Reviewed")
        assert package["approval"]["status"] == "REJECTED"
        assert PostgresRunStore(database_url).get_approval(run_id)["approval"]["status"] == "REJECTED"
        with pytest.raises(RuntimeError):
            restarted.decide_approval(run_id, "approve", "reviewer-1", "Reviewer", "qa_reviewer", "Again")
    finally:
        with psycopg.connect(database_url) as connection:
            connection.execute("DELETE FROM investigation_runs WHERE run_id = %s", (run_id,))
