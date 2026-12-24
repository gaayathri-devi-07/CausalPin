from __future__ import annotations

from datetime import datetime
import tempfile
import uuid
import importlib
from pathlib import Path

from fastapi.testclient import TestClient

from integration.app import app
from member1.coordinator import run_investigation
from member1.gateway_client import TrustGuardGatewayAdapter
from member1.scenario_logic import SCENARIOS


def _adapter(root: Path, label: str) -> TrustGuardGatewayAdapter:
    return TrustGuardGatewayAdapter(
        storage_path=root / label,
        incident_id=f"{label}-{uuid.uuid4()}",
        keys_path=root / "keys",
    )


def test_offline_member2_config_does_not_require_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_READONLY_URL", raising=False)

    from member2.app.config import Settings

    settings = Settings(_env_file=None)

    assert settings.DATABASE_READONLY_URL == ""


def test_all_eight_scenarios_use_member2_verifier_and_signer():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results = {}
        gateways = {}
        for scenario_id in map(str, range(1, 9)):
            gateway = _adapter(root, f"scenario-{scenario_id}")
            gateways[scenario_id] = gateway
            results[scenario_id] = run_investigation(
                dict(SCENARIOS[scenario_id]),
                gateway=gateway,
                mode="replay",
            )

        assert all(
            gateway.ledger.get_all_evidence()
            for key, gateway in gateways.items()
            if key not in {"6", "7"}
        )
        assert results["5"]["secondary_fault"] is True
        assert results["6"]["verdict"] == "FALSE_ALARM"
        assert results["6"]["usage_manifest"]["tool_calls"] == 0
        assert results["7"]["verdict"] == "INCONCLUSIVE"
        assert results["4"]["report_bundle"]["report"]["diagnosis_status"] == "requires_human_review"
        coldchain_ruled_out = results["4"]["ruled_out"]
        assert {item["hypothesis"] for item in coldchain_ruled_out} >= {"sensor_drift", "door_open"}
        evidence_ids = {record["evidence_id"] for record in gateways["4"].evidence_records}
        assert all(
            evidence_id in evidence_ids
            for item in coldchain_ruled_out
            for evidence_id in item["rejected_by_evidence_ids"]
        )
        assert any(event["injection_flagged"] for event in gateways["8"].security_events)
        assert results["8"]["is_false_alarm"] is False
        assert all(results[key]["signature_valid"] for key in ("1", "2", "3", "4", "5", "8"))
        for gateway in gateways.values():
            for record in gateway.ledger.get_all_evidence():
                assert record.event_time <= record.collected_at
        for result in results.values():
            for claim in result["claims"]:
                assert datetime.fromisoformat(claim["cause_ts"]) < datetime.fromisoformat(claim["effect_ts"])


def test_dashboard_api_all_nine_routes_and_signature_tamper_detection(tmp_path, monkeypatch):
    integration_app_module = importlib.import_module("integration.app")
    from integration.store import RunStore

    monkeypatch.setattr(integration_app_module, "store", RunStore(tmp_path / "runs"))
    client = TestClient(app)

    assert client.get("/health").json()["status"] == "healthy"
    assert client.get("/health/database").json() == {"status": "not_configured"}
    assert client.get("/openapi.json").status_code == 200

    scenarios = client.get("/api/v1/scenarios")
    assert scenarios.status_code == 200
    assert len(scenarios.json()["items"]) == 8

    started = client.post("/api/v1/scenarios/1/run", json={"mode": "replay"})
    assert started.status_code == 200, started.text
    run_id = started.json()["run_id"]

    listed = client.get("/api/v1/investigations")
    assert any(item["run_id"] == run_id for item in listed.json()["items"])

    detail_response = client.get(f"/api/v1/investigations/{run_id}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["domino_graph"]["nodes"]
    assert all(
        {"label", "node_kind", "domain", "status", "is_secondary_fault", "evidence_ids"} <= set(node["data"])
        for node in detail["domino_graph"]["nodes"]
    )
    assert all({"edge_status", "evidence_ids"} <= set(edge["data"]) for edge in detail["domino_graph"]["edges"])

    markdown = client.get(f"/api/v1/investigations/{run_id}/report.md")
    assert markdown.status_code == 200
    assert markdown.headers["content-type"].startswith("text/markdown")

    evidence = client.get(f"/api/v1/investigations/{run_id}/evidence")
    assert evidence.status_code == 200
    assert evidence.json()["evidence"]

    custom = client.post(
        "/api/v1/investigations",
        json={"mode": "replay", "signal": {"service": "custom", "metric": "api", "symptom": "HTTP 429"}},
    )
    assert custom.status_code == 200

    usage = client.get("/api/v1/usage-report")
    assert usage.status_code == 200
    assert usage.json()["total_runs"] == 2

    empty_body_signature = client.post(f"/api/v1/investigations/{run_id}/verify-signature", content=b"")
    assert empty_body_signature.json()["signature_valid"] is True

    empty_object_signature = client.post(
        f"/api/v1/investigations/{run_id}/verify-signature",
        json={},
    )
    assert empty_object_signature.json()["signature_valid"] is True

    tampered_report = dict(detail["report"])
    tampered_report["summary"] = "tampered"
    tampered_signature = client.post(
        f"/api/v1/investigations/{run_id}/verify-signature",
        json=tampered_report,
    )
    assert tampered_signature.json()["signature_valid"] is False
    assert tampered_signature.json()["tamper_reason"]

    non_dict_payload = client.post(
        f"/api/v1/investigations/{run_id}/verify-signature",
        json=[],
    )
    assert non_dict_payload.status_code == 422
