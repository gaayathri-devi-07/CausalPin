
from datetime import datetime, timezone, timedelta

import pytest

from backend.verification.app.evidence.collector import EvidenceCollector
from backend.verification.app.evidence.ledger import EvidenceLedger
from backend.verification.app.verifier.models import ProofRequest, CausalClaim
from backend.verification.app.signatures.ed25519_signer import Ed25519Signer
from backend.verification.app.reports.service import DiagnosisReportService


@pytest.fixture
def report_environment(tmp_path):
    # Create isolated evidence storage for this test.
    ledger = EvidenceLedger(
        storage_path=str(tmp_path / "evidence.jsonl"),
        provenance_path=str(tmp_path / "provenance.jsonl"),
    )

    # Generate temporary signing keys.
    private_key_path = tmp_path / "private.pem"
    public_key_path = tmp_path / "public.pem"

    Ed25519Signer.generate_key_pair(
        str(private_key_path),
        str(public_key_path),
    )

    signer = Ed25519Signer()

    service = DiagnosisReportService(
        ledger=ledger,
        signer=signer,
        private_key_path=str(private_key_path),
    )

    return ledger, service, signer, private_key_path, public_key_path


def test_generates_verified_report(report_environment):
    ledger, service, signer, private_key, public_key = report_environment

    collector = EvidenceCollector()

    evidence = collector.collect(
        incident_id="INC-001",
        source_type="application_log",
        source_reference="app.log",
        event_time=datetime.now(timezone.utc) - timedelta(minutes=2),
        content="Database connection pool exhausted.",
    )

    ledger.add_evidence(evidence)

    ledger.add_provenance(
        collector.get_provenance(evidence.evidence_id)
    )

    request = ProofRequest(
        incident_id="INC-001",
        claims=[
            CausalClaim(
                claim_id="CLM-001",
                cause="Database connection pool exhausted",
                effect="API requests failed",
                evidence_ids=[evidence.evidence_id],
            )
        ],
    )

    result = service.generate_report(
        proof_request=request,
        investigation_mode="live",
        summary="Database connection pool exhaustion caused API failures.",
        root_cause="Database connection pool exhausted.",
    )

    report = result["report"]
    signature = result["signature"]

    assert report["diagnosis_status"] == "verified"
    assert report["incident_id"] == "INC-001"
    assert report["evidence_ids"] == [evidence.evidence_id]

    assert signer.verify_report(
        report,
        signature,
        str(public_key),
    )


def test_rejects_report_with_missing_evidence(report_environment):
    ledger, service, signer, private_key, public_key = report_environment

    request = ProofRequest(
        incident_id="INC-002",
        claims=[
            CausalClaim(
                claim_id="CLM-002",
                cause="Database failure",
                effect="Service unavailable",
                evidence_ids=["MISSING-EVIDENCE"],
            )
        ],
    )

    result = service.generate_report(
        proof_request=request,
        investigation_mode="replay",
        summary="Investigation could not verify the proposed cause.",
    )

    assert result["report"]["diagnosis_status"] == "rejected"
    assert "MISSING-EVIDENCE" in result["report"]["proof_result"]["missing_evidence"]


def test_requires_human_review(report_environment):
    ledger, service, signer, private_key, public_key = report_environment

    request = ProofRequest(
        incident_id="INC-003",
        claims=[
            CausalClaim(
                claim_id="CLM-003",
                cause="Temperature excursion",
                effect="Medicine storage risk",
                evidence_ids=["MISSING-COLDCHAIN-EVIDENCE"],
            )
        ],
    )

    result = service.generate_report(
        proof_request=request,
        investigation_mode="live",
        summary="Cold-chain incident requires qualified review.",
        requires_human_review=True,
    )

    assert result["report"]["diagnosis_status"] == "requires_human_review"

    # Human review must not turn failed proof into verified proof.
    assert result["report"]["proof_result"]["status"] == "rejected"


def test_rejects_invalid_investigation_mode(report_environment):
    ledger, service, signer, private_key, public_key = report_environment

    request = ProofRequest(
        incident_id="INC-004",
        claims=[
            CausalClaim(
                claim_id="CLM-004",
                cause="A",
                effect="B",
                evidence_ids=["EV-004"],
            )
        ],
    )

    with pytest.raises(ValueError):
        service.generate_report(
            proof_request=request,
            investigation_mode="simulation",
            summary="Invalid investigation mode test.",
        )


def test_rejects_blank_summary(report_environment):
    ledger, service, signer, private_key, public_key = report_environment

    request = ProofRequest(
        incident_id="INC-005",
        claims=[
            CausalClaim(
                claim_id="CLM-005",
                cause="A",
                effect="B",
                evidence_ids=["EV-005"],
            )
        ],
    )

    with pytest.raises(ValueError):
        service.generate_report(
            proof_request=request,
            investigation_mode="live",
            summary="   ",
        )


def test_replay_mode_generates_report(report_environment):
    ledger, service, signer, private_key, public_key = report_environment

    request = ProofRequest(
        incident_id="INC-006",
        claims=[
            CausalClaim(
                claim_id="CLM-006",
                cause="Cache failure",
                effect="Request failure",
                evidence_ids=["MISSING-EVIDENCE"],
            )
        ],
    )

    result = service.generate_report(
        proof_request=request,
        investigation_mode="replay",
        summary="Replay investigation completed.",
    )

    assert result["report"]["investigation_mode"] == "replay"


def test_signature_fails_after_report_modification(report_environment):
    ledger, service, signer, private_key, public_key = report_environment

    request = ProofRequest(
        incident_id="INC-007",
        claims=[
            CausalClaim(
                claim_id="CLM-007",
                cause="Network failure",
                effect="API failure",
                evidence_ids=["MISSING-EVIDENCE"],
            )
        ],
    )

    result = service.generate_report(
        proof_request=request,
        investigation_mode="live",
        summary="Network investigation completed.",
    )

    modified_report = dict(result["report"])
    modified_report["summary"] = "This report has been modified."

    assert not signer.verify_report(
        modified_report,
        result["signature"],
        str(public_key),
    )
