from __future__ import annotations

from datetime import datetime, timedelta, timezone
import tempfile
import uuid
import importlib
import json
import re
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.api.app import app
from backend.investigation.coordinator import run_investigation
import backend.investigation.coordinator as coordinator_module
from backend.investigation.gateway_client import MockGatewayClient, TrustGuardGatewayAdapter
from backend.investigation.scenario_logic import SCENARIOS


def test_sanitized_signed_report_sample_is_verifiable(tmp_path):
    import hashlib
    import json

    from backend.verification.app.signatures.canonicalization import canonicalize_json
    from backend.verification.app.signatures.ed25519_signer import Ed25519Signer

    sample_path = Path(__file__).resolve().parents[1] / "samples" / "replay_signed_report.json"
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    public_key_path = tmp_path / "sample_public.pem"
    public_key_path.write_text(sample["public_key_pem"], encoding="utf-8")

    assert "private_key" not in sample
    assert hashlib.sha256(canonicalize_json(sample["report"])).hexdigest() == sample["report_sha256"]
    assert Ed25519Signer().verify_report(
        sample["report"],
        sample["signature"],
        str(public_key_path),
    )


def _adapter(root: Path, label: str) -> TrustGuardGatewayAdapter:
    return TrustGuardGatewayAdapter(
        storage_path=root / label,
        incident_id=f"{label}-{uuid.uuid4()}",
        keys_path=root / "keys",
    )


def test_offline_member2_config_does_not_require_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_READONLY_URL", raising=False)

    from backend.verification.app.config import Settings

    assert Settings(_env_file=None).DATABASE_READONLY_URL == ""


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
        assert results["6"]["usage_manifest"]["external_model_calls"] == 0
        assert gateways["6"].fetch_count == 0
        assert results["7"]["verdict"] == "INCONCLUSIVE"
        assert results["7"]["claims"] == []
        assert results["4"]["report_bundle"]["report"]["diagnosis_status"] == "requires_human_review"
        assert any(
            "GUI-0069" in warning
            for warning in results["4"]["report_bundle"]["report"]["warnings"]
        )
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
        assert results["8"]["verdict"] == "INCONCLUSIVE"
        assert results["8"]["rejected_edges"]
        assert results["8"]["verified_edges"] == []
        assert results["8"]["confidence"] < 1.0
        assert any(
            record.trust_status == "suspicious"
            for record in gateways["8"].ledger.get_all_evidence()
        )
        assert len({
            finding["specialist_id"]
            for result in results.values()
            for finding in result["specialist_findings"]
        }) >= 7
        assert all(results[key]["signature_valid"] for key in ("1", "2", "3", "4", "5", "8"))
        for gateway in gateways.values():
            for record in gateway.ledger.get_all_evidence():
                assert record.event_time <= record.collected_at
        for result in results.values():
            for claim in result["claims"]:
                assert datetime.fromisoformat(claim["cause_ts"]) < datetime.fromisoformat(claim["effect_ts"])
                assert claim["causal_relationships"]
                for relationship in claim["causal_relationships"]:
                    assert datetime.fromisoformat(relationship["cause_event_time"]) < datetime.fromisoformat(
                        relationship["effect_event_time"]
                    )
        assert any(
            claim["domain"] == "security" and claim["is_secondary_fault"]
            for claim in results["5"]["claims"]
        )


def test_high_confidence_model_claims_cannot_override_suspicious_evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "synthetic-provider-test-key")
    adapter_class = coordinator_module.LLMAdapter

    def adapter_factory(mode=None):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/models"):
                return httpx.Response(200, json={
                    "models": [{
                        "name": "models/gemini-3.6-flash",
                        "supportedGenerationMethods": ["generateContent"],
                    }],
                })
            prompt = json.loads(request.content)["contents"][0]["parts"][0]["text"]
            specialist_id = re.search(r"Specialist ID: ([a-z0-9_]+)", prompt).group(1)
            ids_text = re.search(r"Available evidence_ids: \[([^\]]*)\]", prompt).group(1)
            evidence_ids = [item.strip() for item in ids_text.split(",") if item.strip()]
            response = {
                "specialist_id": specialist_id,
                "status": "findings",
                "candidate_root_causes": [{
                    "hypothesis": "Model asserts a high-confidence cause",
                    "evidence_ids": evidence_ids,
                    "confidence": 1.0,
                    "causal_relationships": [{
                        "cause": "trusted cause claim",
                        "effect": "service failure",
                        "cause_evidence_ids": [evidence_ids[0]],
                        "effect_evidence_ids": [evidence_ids[-1]],
                    }],
                }],
                "confidence": 1.0,
            }
            return httpx.Response(200, json={
                "candidates": [{
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": json.dumps(response)}]},
                }],
                "usageMetadata": {"promptTokenCount": 17, "candidatesTokenCount": 9},
            })

        return adapter_class(
            mode,
            provider="gemini",
            request_transport=httpx.MockTransport(handler),
        )

    monkeypatch.setattr(coordinator_module, "LLMAdapter", adapter_factory)
    gateway = TrustGuardGatewayAdapter(
        member2_gateway=MockGatewayClient(),
        storage_path=tmp_path / "ledger",
        incident_id="high-confidence-injection-test",
        keys_path=tmp_path / "keys",
        evidence_mode="live",
    )

    result = run_investigation(
        dict(SCENARIOS["8"]),
        gateway=gateway,
        mode="live",
    )

    assert all(finding["confidence"] == 1.0 for finding in result["specialist_findings"])
    assert result["verdict"] == "INCONCLUSIVE"
    assert result["verified_edges"] == []
    assert result["rejected_edges"]
    assert result["confidence"] < 1.0
    assert all(record["trust_status"] == "suspicious" for record in gateway.evidence_records)


def test_member2_rejects_reversed_source_timestamps():
    from backend.verification.app.verifier.engine import ProofVerificationEngine
    from backend.verification.app.verifier.models import (
        CausalClaim,
        ProofRequest,
        TemporalRelationship,
    )

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        gateway = _adapter(root, "temporal")
        result = run_investigation(
            dict(SCENARIOS["2"]),
            gateway=gateway,
            mode="replay",
        )
        claim_data = result["claims"][0]
        relationship_data = dict(claim_data["causal_relationships"][0])
        cause_time = relationship_data["cause_event_time"]
        relationship_data["cause_event_time"] = relationship_data["effect_event_time"]
        relationship_data["effect_event_time"] = cause_time
        temporal = TemporalRelationship.model_validate(relationship_data)
        claim = CausalClaim(
            claim_id=claim_data["claim_id"],
            cause=claim_data["from_node"],
            effect=claim_data["to_node"],
            evidence_ids=claim_data["evidence_ids"],
        )

        proof = ProofVerificationEngine(gateway.ledger).verify(ProofRequest(
            incident_id=gateway.incident_id,
            claims=[claim],
            temporal_relationships=[temporal],
        ))

        assert proof.status == "rejected"
        assert any("timestamps" in item.reason for item in proof.rejected_claims)


def test_member2_rejects_fabricated_and_contradictory_temporal_evidence():
    from backend.verification.app.verifier.engine import ProofVerificationEngine
    from backend.verification.app.verifier.models import CausalClaim, ProofRequest, TemporalRelationship

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        gateway = _adapter(root, "temporal-integrity")
        result = run_investigation(dict(SCENARIOS["2"]), gateway=gateway, mode="replay")
        claim_data = result["claims"][0]
        base_relationship = claim_data["causal_relationships"][0]
        claim = CausalClaim(
            claim_id=claim_data["claim_id"],
            cause=claim_data["from_node"],
            effect=claim_data["to_node"],
            evidence_ids=claim_data["evidence_ids"],
        )
        verifier = ProofVerificationEngine(gateway.ledger)
        records = {record.evidence_id: record for record in gateway.ledger.get_all_evidence()}
        provenance = {
            item.evidence_id: item
            for item in gateway.ledger.get_all_provenance()
        }

        def bind_source(data, phase, evidence_id):
            source = records[evidence_id]
            source_provenance = provenance[evidence_id]
            data[f"{phase}_event_id"] = evidence_id
            data[f"{phase}_event_time"] = source.event_time.isoformat()
            data[f"{phase}_collected_at"] = source.collected_at.isoformat()
            data[f"{phase}_timestamp_provenance"] = source_provenance.source_metadata["timestamp_source"]
            data[f"{phase}_uncertainty_seconds"] = source_provenance.source_metadata[
                "timestamp_uncertainty_seconds"
            ]

        fabricated_data = dict(base_relationship)
        fabricated_data["cause_event_time"] = (
            datetime.fromisoformat(fabricated_data["cause_event_time"]) + timedelta(seconds=1)
        ).isoformat()
        fabricated = verifier.verify(ProofRequest(
            incident_id=gateway.incident_id,
            claims=[claim],
            temporal_relationships=[TemporalRelationship.model_validate(fabricated_data)],
        ))

        evidence_ids = claim_data["evidence_ids"]
        contradictory_data = dict(base_relationship)
        contradictory_data["cause_evidence_ids"] = [evidence_ids[-1]]
        contradictory_data["effect_evidence_ids"] = [evidence_ids[0]]
        bind_source(contradictory_data, "cause", evidence_ids[-1])
        bind_source(contradictory_data, "effect", evidence_ids[0])
        contradictory = verifier.verify(ProofRequest(
            incident_id=gateway.incident_id,
            claims=[claim],
            temporal_relationships=[TemporalRelationship.model_validate(contradictory_data)],
        ))

        normalized_data = dict(base_relationship)
        normalized_data["cause_event_time"] = datetime.fromisoformat(
            normalized_data["cause_event_time"]
        ).astimezone(timezone(timedelta(hours=2))).isoformat()
        normalized = verifier.verify(ProofRequest(
            incident_id=gateway.incident_id,
            claims=[claim],
            temporal_relationships=[TemporalRelationship.model_validate(normalized_data)],
        ))

        assert fabricated.status == "rejected"
        assert contradictory.status == "rejected"
        assert normalized.status == "verified"


def test_member2_rejects_circular_causal_claims():
    from backend.verification.app.verifier.engine import ProofVerificationEngine
    from backend.verification.app.verifier.models import CausalClaim, ProofRequest

    with tempfile.TemporaryDirectory() as temporary:
        gateway = _adapter(Path(temporary), "circular-proof")
        result = run_investigation(dict(SCENARIOS["2"]), gateway=gateway, mode="replay")
        claim_data = result["claims"][0]
        forward = CausalClaim(
            claim_id="forward-edge",
            cause=claim_data["from_node"],
            effect=claim_data["to_node"],
            evidence_ids=claim_data["evidence_ids"],
        )
        reverse = CausalClaim(
            claim_id="reverse-edge",
            cause=claim_data["to_node"],
            effect=claim_data["from_node"],
            evidence_ids=claim_data["evidence_ids"],
        )

        proof = ProofVerificationEngine(gateway.ledger).verify(ProofRequest(
            incident_id=gateway.incident_id,
            claims=[forward, reverse],
        ))

        assert proof.status == "rejected"
        assert len(proof.rejected_claims) == 2
        assert all("cycle" in item.reason for item in proof.rejected_claims)


def test_dashboard_api_all_nine_routes_and_signature_tamper_detection(tmp_path, monkeypatch):
    integration_app_module = importlib.import_module("backend.api.app")
    from backend.api.store import RunStore
    try:
        from backend.verification.app.config import settings
    except ValidationError:
        settings = None

    monkeypatch.delenv("DATABASE_READONLY_URL", raising=False)
    if settings is not None:
        monkeypatch.setattr(settings, "DATABASE_READONLY_URL", "")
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
    first_record = evidence.json()["evidence"][0]
    assert first_record["redacted_content"]
    assert first_record["source_ref"] == first_record["source_reference"]
    assert first_record["timestamp_utc"] == first_record["event_time"]

    custom = client.post(
        "/api/v1/investigations",
        json={
            "mode": "replay",
            "signal": {
                "service": "custom",
                "metric": "api",
                "symptom": "HTTP 429 api_key=synthetic_api_credential_456789",
            },
        },
    )
    assert custom.status_code == 200
    custom_detail = client.get(f"/api/v1/investigations/{custom.json()['run_id']}")
    assert "synthetic_api_credential_456789" not in custom_detail.text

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
