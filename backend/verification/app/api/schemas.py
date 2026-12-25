
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from backend.verification.app.verifier.models import CausalClaim


class EvidenceCollectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    source_reference: str = Field(min_length=1)
    event_time: datetime
    content: str
    collection_method: str = "api_collection"
    collector_identity: str = "causalpin-api"


class ProofVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(min_length=1)
    claims: list[CausalClaim] = Field(min_length=1)


class DiagnosisReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(min_length=1)
    claims: list[CausalClaim] = Field(min_length=1)

    investigation_mode: str
    summary: str = Field(min_length=1)
    root_cause: str | None = None

    warnings: list[str] = Field(default_factory=list)
    requires_human_review: bool = False

