
import pytest
from pydantic import ValidationError

from backend.verification.app.verifier.models import (
    CausalClaim,
    ProofRequest,
    ClaimVerification,
    ProofResult,
)


def test_creates_valid_causal_claim():
    claim = CausalClaim(
        cause="Database connection failure",
        effect="API requests failing",
        evidence_ids=["EV-001", "EV-002"],
    )

    assert claim.cause == "Database connection failure"
    assert len(claim.evidence_ids) == 2
    assert claim.claim_id


def test_rejects_blank_cause():
    with pytest.raises(ValidationError):
        CausalClaim(
            cause=" ",
            effect="API requests failing",
            evidence_ids=["EV-001"],
        )


def test_rejects_blank_effect():
    with pytest.raises(ValidationError):
        CausalClaim(
            cause="Database failure",
            effect=" ",
            evidence_ids=["EV-001"],
        )


def test_rejects_duplicate_evidence_ids():
    with pytest.raises(ValidationError):
        CausalClaim(
            cause="Database failure",
            effect="API failure",
            evidence_ids=["EV-001", "EV-001"],
        )


def test_creates_valid_proof_request():
    claim = CausalClaim(
        cause="Database failure",
        effect="API failure",
        evidence_ids=["EV-001"],
    )

    request = ProofRequest(
        incident_id="INC-001",
        claims=[claim],
    )

    assert request.incident_id == "INC-001"
    assert len(request.claims) == 1


def test_rejects_proof_request_without_claims():
    with pytest.raises(ValidationError):
        ProofRequest(
            incident_id="INC-001",
            claims=[],
        )


def test_rejects_duplicate_claim_ids():
    claim1 = CausalClaim(
        claim_id="CLAIM-001",
        cause="Database failure",
        effect="API failure",
        evidence_ids=["EV-001"],
    )

    claim2 = CausalClaim(
        claim_id="CLAIM-001",
        cause="Network failure",
        effect="API timeout",
        evidence_ids=["EV-002"],
    )

    with pytest.raises(ValidationError):
        ProofRequest(
            incident_id="INC-001",
            claims=[claim1, claim2],
        )


def test_creates_valid_claim_verification():
    result = ClaimVerification(
        claim_id="CLAIM-001",
        status="verified",
        reason="Supporting evidence exists.",
        supported_evidence_ids=["EV-001"],
    )

    assert result.status == "verified"


def test_rejects_invalid_claim_status():
    with pytest.raises(ValidationError):
        ClaimVerification(
            claim_id="CLAIM-001",
            status="pending",
            reason="Not checked.",
        )


def test_creates_valid_proof_result():
    result = ProofResult(
        incident_id="INC-001",
        status="verified",
    )

    assert result.incident_id == "INC-001"
    assert result.status == "verified"
    assert result.verified_claims == []
    assert result.rejected_claims == []


def test_rejects_invalid_proof_status():
    with pytest.raises(ValidationError):
        ProofResult(
            incident_id="INC-001",
            status="unknown",
        )
