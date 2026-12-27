import json
from datetime import datetime, timedelta, timezone

from backend.investigation.contracts import Domain, EvidenceResponse, FailureClass
from backend.investigation.specialists import SpecialistAgent


def specialist():
    return SpecialistAgent(
        "data_quality", "Data Quality", Domain.INFRASTRUCTURE,
        FailureClass.DATA_PIPELINE_FAILURE, "inventory_pipeline", "pipeline alert",
        lambda _: True, strategy="inspect evidence", evidence_requirements="two source events",
    )


def event(evidence_id, when, component, depends_on, correlation_id="trace-1", flagged=False):
    return EvidenceResponse(
        evidence_id=evidence_id,
        source_ref=f"source:{evidence_id}",
        timestamp_utc=when,
        redacted_content=json.dumps({
            "component": component, "event": "failed", "state": "error",
            "depends_on": depends_on, "correlation_id": correlation_id,
        }),
        injection_flagged=flagged,
        status="OK",
    )


def test_observed_mode_requires_a_shared_trace_and_declared_dependency():
    now = datetime.now(timezone.utc) - timedelta(seconds=5)
    source = event("source", now, "orders-source", [])
    effect = event("effect", now + timedelta(seconds=1), "orders-api", ["orders-source"])
    result = specialist()._observed_response([source, effect])
    assert result.status == "findings"
    assert result.candidate_root_causes[0].evidence_ids == ["source", "effect"]
    assert result.candidate_root_causes[0].confidence < 1.0

    unrelated = event("effect", now + timedelta(seconds=1), "orders-api", ["orders-source"], "other-trace")
    assert specialist()._observed_response([source, unrelated]).candidate_root_causes == []
    assert specialist()._observed_response([source, event("effect", now + timedelta(seconds=1), "orders-api", [])]).candidate_root_causes == []
    assert specialist()._observed_response([source, event("effect", now + timedelta(seconds=1), "orders-api", ["orders-source"], flagged=True)]).candidate_root_causes == []
