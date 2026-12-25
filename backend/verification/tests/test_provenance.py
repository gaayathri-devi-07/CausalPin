
from datetime import datetime, timezone, timedelta

import pytest
from pydantic import ValidationError

from backend.verification.app.evidence.provenance import EvidenceProvenance


def create_valid_provenance():
    now = datetime.now(timezone.utc)

    return EvidenceProvenance(
        evidence_id="EV-001",
        source_type="application_log",
        source_reference="server-01",
        collection_method="log_file_read",
        collector_identity="causalpin-member2",
        collected_at=now,
        source_timestamp=now - timedelta(minutes=5),
        source_metadata={"environment": "development"},
    )


def test_creates_valid_provenance():
    provenance = create_valid_provenance()

    assert provenance.evidence_id == "EV-001"
    assert provenance.source_type == "application_log"
    assert provenance.collector_identity == "causalpin-member2"


def test_generates_collection_timestamp():
    provenance = create_valid_provenance()

    assert provenance.collected_at.tzinfo is not None


def test_rejects_blank_evidence_id():
    now = datetime.now(timezone.utc)

    with pytest.raises(ValidationError):
        EvidenceProvenance(
            evidence_id="",
            source_type="application_log",
            source_reference="server-01",
            collection_method="log_file_read",
            collector_identity="causalpin-member2",
            collected_at=now,
            source_timestamp=now,
        )


def test_rejects_missing_timezone():
    with pytest.raises(ValidationError):
        EvidenceProvenance(
            evidence_id="EV-002",
            source_type="database",
            source_reference="postgres-01",
            collection_method="readonly_sql_query",
            collector_identity="causalpin-member2",
            collected_at=datetime.now(),
            source_timestamp=datetime.now(timezone.utc),
        )


def test_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        EvidenceProvenance(
            evidence_id="EV-003",
            source_type="api",
            source_reference="payment-api",
            collection_method="api_request",
            collector_identity="causalpin-member2",
            source_timestamp=datetime.now(timezone.utc),
            unexpected_field="not_allowed",
        )


def test_preserves_source_metadata():
    provenance = create_valid_provenance()

    assert provenance.source_metadata["environment"] == "development"
