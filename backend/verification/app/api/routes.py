
from datetime import timezone

from fastapi import APIRouter, HTTPException

from backend.verification.app.api.schemas import (
    EvidenceCollectionRequest,
    ProofVerificationRequest,
    DiagnosisReportRequest,
)

from backend.verification.app.evidence.collector import EvidenceCollector
from backend.verification.app.evidence.ledger import EvidenceLedger
from backend.verification.app.verifier.models import ProofRequest
from backend.verification.app.verifier.engine import ProofVerificationEngine

from backend.verification.app.signatures.ed25519_signer import Ed25519Signer
from backend.verification.app.reports.service import DiagnosisReportService

from backend.verification.app.config import settings


router = APIRouter(prefix="/api/v1", tags=["Member 2"])


# Shared application components.
ledger = EvidenceLedger(
    storage_path=f"{settings.EVIDENCE_STORAGE_PATH}/ledger.jsonl",
    provenance_path=f"{settings.EVIDENCE_STORAGE_PATH}/provenance.jsonl",
)

collector = EvidenceCollector()
signer = Ed25519Signer()

PRIVATE_KEY_PATH = None if Ed25519Signer.environment_key_pair() else "backend/verification/keys/private_key.pem"
PUBLIC_KEY_PATH = None if Ed25519Signer.environment_key_pair() else "backend/verification/keys/public_key.pem"


def get_report_service():
    return DiagnosisReportService(
        ledger=ledger,
        signer=signer,
        private_key_path=PRIVATE_KEY_PATH,
    )


@router.post("/evidence")
def collect_evidence(request: EvidenceCollectionRequest):
    try:
        if request.event_time.tzinfo is None or request.event_time.utcoffset() is None:
            raise HTTPException(
                status_code=422,
                detail="Evidence event_time must include a timezone.",
            )

        evidence = collector.collect(
            incident_id=request.incident_id,
            source_type=request.source_type,
            source_reference=request.source_reference,
            event_time=request.event_time,
            content=request.content,
            collection_method=request.collection_method,
            collector_identity=request.collector_identity,
        )

        provenance = collector.get_provenance(evidence.evidence_id)

        ledger.add_evidence(evidence)
        ledger.add_provenance(provenance)

        return {
            "message": "Evidence collected successfully.",
            "evidence": evidence.model_dump(mode="json"),
            "provenance": provenance.model_dump(mode="json"),
        }

    except HTTPException:
        raise

    except (ValueError, TypeError) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Evidence storage operation failed.",
        )


@router.get("/evidence/{incident_id}")
def get_incident_evidence(incident_id: str):
    try:
        records = [
            record.model_dump(mode="json")
            for record in ledger.get_all_evidence()
            if record.incident_id == incident_id
        ]

        return {
            "incident_id": incident_id,
            "count": len(records),
            "evidence": records,
        }

    except (ValueError, OSError):
        raise HTTPException(
            status_code=500,
            detail="Evidence ledger integrity or storage error.",
        )


@router.post("/proof/verify")
def verify_proof(request: ProofVerificationRequest):
    try:
        proof_request = ProofRequest(
            incident_id=request.incident_id,
            claims=request.claims,
        )

        verifier = ProofVerificationEngine(ledger)

        result = verifier.verify(proof_request)

        return result.model_dump(mode="json")

    except (ValueError, OSError):
        raise HTTPException(
            status_code=400,
            detail="Proof verification could not be completed.",
        )


@router.post("/reports/generate")
def generate_diagnosis_report(request: DiagnosisReportRequest):
    try:
        proof_request = ProofRequest(
            incident_id=request.incident_id,
            claims=request.claims,
        )

        service = get_report_service()

        result = service.generate_report(
            proof_request=proof_request,
            investigation_mode=request.investigation_mode,
            summary=request.summary,
            root_cause=request.root_cause,
            warnings=request.warnings,
            requires_human_review=request.requires_human_review,
        )

        return result

    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Signing key is unavailable. Report signing is not ready.",
        )

    except (ValueError, TypeError) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@router.post("/reports/verify-signature")
def verify_report_signature(payload: dict):
    try:
        report = payload["report"]
        signature = payload["signature"]

        if not isinstance(report, dict) or not isinstance(signature, dict):
            raise ValueError("Invalid report or signature structure.")

        signer_instance = Ed25519Signer()

        valid = signer_instance.verify_report(
            report=report,
            signature_data=signature,
            public_key_path=PUBLIC_KEY_PATH,
        )

        return {
            "signature_valid": valid,
            "algorithm": "Ed25519",
        }

    except (KeyError, ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid signature verification request.",
        )

    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Public signing key is unavailable.",
        )
