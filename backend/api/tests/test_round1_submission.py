from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient

from backend.api.app import app
from backend.investigation.coordinator import run_investigation
from backend.investigation.gateway_client import BundleEvidenceGateway, TrustGuardGatewayAdapter


def test_unseen_bundle_diagnosis_cites_only_retrieved_evidence(tmp_path):
    now = datetime.now(timezone.utc) - timedelta(minutes=20)
    records = [
        {"tool": "http_429", "event_time": (now + timedelta(seconds=index * 10)).isoformat(),
         "content": "HTTP 429 rate limit exceeded", "evidence_id": f"source-{index}"}
        for index in range(2)
    ]
    gateway = TrustGuardGatewayAdapter(
        member2_gateway=BundleEvidenceGateway(records),
        storage_path=tmp_path / "run", keys_path=tmp_path / "keys", incident_id=str(uuid.uuid4()),
    )
    result = run_investigation(
        {"service": "new-api", "metric": "availability", "symptom": "HTTP 429 rate limit", "evidence": records},
        gateway=gateway, mode="replay",
    )
    assert result["verdict"] == "DIAGNOSED"
    assert result["confidence"] < 1.0
    assert len(gateway.evidence_records) == 2
    assert all(set(claim["evidence_ids"]) <= {item["evidence_id"] for item in gateway.evidence_records} for claim in result["claims"])


def test_custom_signal_without_bundle_does_not_get_practice_fixture():
    client = TestClient(app)
    created = client.post("/api/v1/investigations", json={
        "mode": "replay", "signal": {"service": "new-api", "metric": "availability", "symptom": "HTTP 429 rate limit"},
    })
    assert created.status_code == 200
    run_id = created.json()["run_id"]
    diagnosis = client.get(f"/api/v1/investigations/{run_id}/diagnosis.json")
    assert diagnosis.status_code == 200
    assert diagnosis.json()["status"] == "INCONCLUSIVE"
    assert diagnosis.json()["evidence"] == []
    markdown = client.get(f"/api/v1/investigations/{run_id}/diagnosis.md")
    assert markdown.status_code == 200
    assert "No evidence retrieved" in markdown.text
