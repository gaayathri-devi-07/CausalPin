
from uuid import uuid4

from backend.verification.app.evidence.ledger import EvidenceLedger
from backend.verification.app.verifier.engine import ProofVerificationEngine
from backend.verification.app.verifier.models import ProofRequest
from backend.verification.app.reports.models import DiagnosisReport
from backend.verification.app.signatures.ed25519_signer import Ed25519Signer


class DiagnosisReportService:
    """
    Generates independently verified and digitally signed
    CausalPin diagnosis reports.
    """

    def __init__(
        self,
        ledger: EvidenceLedger,
        signer: Ed25519Signer,
        private_key_path: str | None,
    ):
        self.ledger = ledger
        self.verifier = ProofVerificationEngine(ledger)
        self.signer = signer
        self.private_key_path = private_key_path

    def generate_report(
        self,
        proof_request: ProofRequest,
        investigation_mode: str,
        summary: str,
        root_cause: str | None = None,
        warnings: list[str] | None = None,
        requires_human_review: bool = False,
    ) -> dict:
        """
        Verify claims, construct a diagnosis report,
        and sign its canonical JSON representation.

        The proof result is always generated internally.
        """

        if investigation_mode not in {"live", "replay"}:
            raise ValueError(
                "Investigation mode must be 'live' or 'replay'."
            )

        if not summary or not summary.strip():
            raise ValueError("Report summary cannot be blank.")

        # 1. Retrieve evidence and verify the incident's claims.
        proof_result = self.verifier.verify(proof_request)

        # 2. Determine report status without overriding
        #    a failed or partially verified proof.
        if requires_human_review:
            diagnosis_status = "requires_human_review"

        else:
            diagnosis_status = proof_result.status

        # 3. Collect evidence IDs from the request.
        evidence_ids = sorted({
            evidence_id
            for claim in proof_request.claims
            for evidence_id in claim.evidence_ids
        })

        # 4. Build the report using the verifier's actual result.
        report = DiagnosisReport(
            report_id=str(uuid4()),
            incident_id=proof_request.incident_id,
            investigation_mode=investigation_mode,
            diagnosis_status=diagnosis_status,
            summary=summary,
            root_cause=root_cause,
            causal_claims=[
                claim.model_dump(mode="json")
                for claim in proof_request.claims
            ],
            evidence_ids=evidence_ids,
            proof_result=proof_result.model_dump(mode="json"),
            warnings=warnings or [],
        )

        # 5. Convert the report to a JSON-compatible dictionary.
        report_payload = report.model_dump(mode="json")

        # 6. Sign the complete report payload.
        signature = self.signer.sign_report(
            report=report_payload,
            private_key_path=self.private_key_path,
        )

        # 7. Return the report and detached signature separately.
        return {
            "report": report_payload,
            "signature": signature,
        }
