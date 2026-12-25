
from datetime import datetime, timedelta, timezone

from backend.verification.app.evidence.models import EvidenceRecord
from backend.verification.app.evidence.hashing import calculate_sha256
from backend.verification.app.evidence.ledger import EvidenceLedger

from backend.verification.app.verifier.models import (
    CausalClaim,
    ProofRequest,
)

from backend.verification.app.verifier.engine import ProofVerificationEngine


def create_evidence(
    incident_id="INC-001",
    trust_status="untrusted",
    event_time=None,
    collected_at=None,
):
    content = "Database connection timeout detected."

    if event_time is None:
        event_time = datetime.now(timezone.utc) - timedelta(minutes=5)

    if collected_at is None:
        collected_at = datetime.now(timezone.utc)

    return EvidenceRecord(
        incident_id=incident_id,
        source_type="application_log",
        source_reference="app.log",
        event_time=event_time,
        collected_at=collected_at,
        content=content,
        trust_status=trust_status,
        content_hash=calculate_sha256(content),
    )


def create_ledger(tmp_path, evidence_records):
    ledger = EvidenceLedger(
        storage_path=str(tmp_path / "evidence.jsonl"),
        provenance_path=str(tmp_path / "provenance.jsonl"),
    )

    for evidence in evidence_records:
        ledger.add_evidence(evidence)

    return ledger


def test_verifies_claim_with_valid_evidence(tmp_path):
    evidence = create_evidence()
    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                cause="Database connection failure",
                effect="API requests failing",
                evidence_ids=[evidence.evidence_id],
            )
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "verified"
    assert len(result.verified_claims) == 1
    assert len(result.rejected_claims) == 0


def test_rejects_missing_evidence(tmp_path):
    ledger = create_ledger(tmp_path, [])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                cause="Database failure",
                effect="API failure",
                evidence_ids=["UNKNOWN-EVIDENCE"],
            )
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "rejected"
    assert "UNKNOWN-EVIDENCE" in result.missing_evidence


def test_rejects_evidence_from_another_incident(tmp_path):
    evidence = create_evidence(incident_id="INC-002")
    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                cause="Database failure",
                effect="API failure",
                evidence_ids=[evidence.evidence_id],
            )
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "rejected"
    assert "another incident" in result.rejected_claims[0].reason


def test_rejects_suspicious_evidence(tmp_path):
    evidence = create_evidence(trust_status="suspicious")
    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                cause="Database failure",
                effect="API failure",
                evidence_ids=[evidence.evidence_id],
            )
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "rejected"
    assert "suspicious" in result.rejected_claims[0].reason


def test_rejects_claim_without_evidence(tmp_path):
    ledger = create_ledger(tmp_path, [])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                cause="Database failure",
                effect="API failure",
                evidence_ids=[],
            )
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "rejected"
    assert "no supporting evidence" in result.rejected_claims[0].reason


def test_rejects_evidence_with_future_event_time(tmp_path):
    now = datetime.now(timezone.utc)

    evidence = create_evidence(
        event_time=now + timedelta(minutes=5),
        collected_at=now,
    )

    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                cause="Database failure",
                effect="API failure",
                evidence_ids=[evidence.evidence_id],
            )
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "rejected"
    assert "later than its collection time" in result.rejected_claims[0].reason


def test_detects_causal_cycle(tmp_path):
    evidence = create_evidence()
    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                claim_id="CLAIM-001",
                cause="Database failure",
                effect="API failure",
                evidence_ids=[evidence.evidence_id],
            ),
            CausalClaim(
                claim_id="CLAIM-002",
                cause="API failure",
                effect="Database failure",
                evidence_ids=[evidence.evidence_id],
            ),
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "rejected"
    assert any("cycle" in error for error in result.errors)


def test_returns_partially_verified_result(tmp_path):
    evidence = create_evidence()
    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                claim_id="CLAIM-001",
                cause="Database failure",
                effect="API failure",
                evidence_ids=[evidence.evidence_id],
            ),
            CausalClaim(
                claim_id="CLAIM-002",
                cause="Network failure",
                effect="API timeout",
                evidence_ids=["UNKNOWN-EVIDENCE"],
            ),
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "partially_verified"
    assert len(result.verified_claims) == 1
    assert len(result.rejected_claims) == 1

def test_independent_claim_survives_unrelated_cycle(tmp_path):
    evidence = create_evidence()
    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                claim_id="CLAIM-001",
                cause="Database failure",
                effect="API failure",
                evidence_ids=[evidence.evidence_id],
            ),
            CausalClaim(
                claim_id="CLAIM-002",
                cause="API failure",
                effect="Database failure",
                evidence_ids=[evidence.evidence_id],
            ),
            CausalClaim(
                claim_id="CLAIM-003",
                cause="High CPU usage",
                effect="Request timeout",
                evidence_ids=[evidence.evidence_id],
            ),
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "partially_verified"

    rejected_ids = {
        claim.claim_id
        for claim in result.rejected_claims
    }

    verified_ids = {
        claim.claim_id
        for claim in result.verified_claims
    }

    assert "CLAIM-001" in rejected_ids
    assert "CLAIM-002" in rejected_ids
    assert "CLAIM-003" in verified_ids

def test_rejects_self_referencing_causal_claim(tmp_path):
    evidence = create_evidence()
    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                claim_id="CLAIM-SELF",
                cause="Database failure",
                effect="Database failure",
                evidence_ids=[evidence.evidence_id],
            ),
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "rejected"
    assert len(result.rejected_claims) == 1
    assert "cycle" in result.rejected_claims[0].reason.lower()
    assert any("cycle" in error.lower() for error in result.errors)

def test_accepts_evidence_with_different_timezone_offsets(tmp_path):
    event_time = datetime.fromisoformat(
        "2026-12-21T10:00:00+05:30"
    )

    collected_at = datetime.fromisoformat(
        "2026-12-21T05:00:00+00:00"
    )

    evidence = create_evidence(
        event_time=event_time,
        collected_at=collected_at,
    )

    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                cause="Database failure",
                effect="API failure",
                evidence_ids=[evidence.evidence_id],
            )
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "verified"


def test_rejects_event_time_equal_to_future_collection_time(tmp_path):
    event_time = datetime.fromisoformat(
        "2026-12-21T12:00:00+00:00"
    )

    collected_at = datetime.fromisoformat(
        "2026-12-21T11:00:00+00:00"
    )

    evidence = create_evidence(
        event_time=event_time,
        collected_at=collected_at,
    )

    ledger = create_ledger(tmp_path, [evidence])

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                cause="Database failure",
                effect="API failure",
                evidence_ids=[evidence.evidence_id],
            )
        ],
    )

    result = ProofVerificationEngine(ledger).verify(request)

    assert result.status == "rejected"
