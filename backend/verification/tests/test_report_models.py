import pytest
from datetime import datetime, timezone
from pydantic import ValidationError

from backend.verification.app.reports.models import DiagnosisReport


def create_valid_report():
    return {
        "report_id": "RPT-001",
        "incident_id": "INC-001",
        "investigation_mode": "live",
        "diagnosis_status": "verified",
        "summary": "Database connection failure identified.",
        "root_cause": "Database connection pool exhausted.",
        "causal_claims": [
            {
                "cause": "Connection pool exhausted",
                "effect": "API requests failed",
            }
        ],
        "evidence_ids": ["EV-001"],
        "proof_result": {
            "status": "verified",
            "verified_claims": ["CLM-001"],
        },
        "warnings": [],
    }


def test_creates_valid_report():
    report = DiagnosisReport(**create_valid_report())

    assert report.report_id == "RPT-001"
    assert report.incident_id == "INC-001"
    assert report.investigation_mode == "live"
    assert report.diagnosis_status == "verified"


def test_generated_at_has_timezone():
    report = DiagnosisReport(**create_valid_report())

    assert report.generated_at.tzinfo is not None


def test_rejects_blank_report_id():
    data = create_valid_report()
    data["report_id"] = "   "

    with pytest.raises(ValidationError):
        DiagnosisReport(**data)


def test_rejects_blank_incident_id():
    data = create_valid_report()
    data["incident_id"] = ""

    with pytest.raises(ValidationError):
        DiagnosisReport(**data)


def test_rejects_blank_summary():
    data = create_valid_report()
    data["summary"] = "   "

    with pytest.raises(ValidationError):
        DiagnosisReport(**data)


def test_rejects_invalid_investigation_mode():
    data = create_valid_report()
    data["investigation_mode"] = "simulation"

    with pytest.raises(ValidationError):
        DiagnosisReport(**data)


def test_rejects_invalid_diagnosis_status():
    data = create_valid_report()
    data["diagnosis_status"] = "successful"

    with pytest.raises(ValidationError):
        DiagnosisReport(**data)


def test_rejects_extra_fields():
    data = create_valid_report()
    data["unknown_field"] = "unexpected"

    with pytest.raises(ValidationError):
        DiagnosisReport(**data)


def test_rejects_timestamp_without_timezone():
    data = create_valid_report()
    data["generated_at"] = datetime(2026, 12, 21, 10, 0, 0)

    with pytest.raises(ValidationError):
        DiagnosisReport(**data)


def test_supports_human_review_status():
    data = create_valid_report()
    data["diagnosis_status"] = "requires_human_review"

    report = DiagnosisReport(**data)

    assert report.diagnosis_status == "requires_human_review"


def test_supports_replay_mode():
    data = create_valid_report()
    data["investigation_mode"] = "replay"

    report = DiagnosisReport(**data)

    assert report.investigation_mode == "replay"