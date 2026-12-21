
from uuid import uuid4
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CausalClaim(BaseModel):
    """
    Represents one proposed cause-and-effect relationship.
    """

    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(
        default_factory=lambda: str(uuid4()),
        min_length=1,
    )

    cause: str = Field(min_length=1)
    effect: str = Field(min_length=1)

    evidence_ids: list[str] = Field(default_factory=list)

    @field_validator("claim_id", "cause", "effect")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("evidence_ids")
    @classmethod
    def validate_evidence_ids(cls, value: list[str]) -> list[str]:
        for evidence_id in value:
            if not isinstance(evidence_id, str) or not evidence_id.strip():
                raise ValueError("Evidence IDs cannot be blank.")

        if len(value) != len(set(value)):
            raise ValueError("Duplicate evidence IDs are not allowed.")

        return value


class ProofRequest(BaseModel):
    """
    Input submitted to the deterministic proof verifier.
    """

    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(min_length=1)
    claims: list[CausalClaim] = Field(min_length=1)

    @field_validator("incident_id")
    @classmethod
    def reject_blank_incident_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Incident ID cannot be blank.")
        return value

    @model_validator(mode="after")
    def validate_unique_claim_ids(self):
        claim_ids = [
            claim.claim_id
            for claim in self.claims
        ]

        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("Duplicate claim IDs are not allowed.")

        return self


class ClaimVerification(BaseModel):
    """
    Result of verifying one causal claim.
    """

    model_config = ConfigDict(extra="forbid")

    claim_id: str
    status: Literal["verified", "rejected"]
    reason: str

    supported_evidence_ids: list[str] = Field(default_factory=list)
    missing_evidence_ids: list[str] = Field(default_factory=list)


class ProofResult(BaseModel):
    """
    Overall result returned by the proof verifier.
    """

    model_config = ConfigDict(extra="forbid")

    incident_id: str

    status: Literal[
        "verified",
        "rejected",
        "partially_verified",
    ]

    verified_claims: list[ClaimVerification] = Field(
        default_factory=list
    )

    rejected_claims: list[ClaimVerification] = Field(
        default_factory=list
    )

    missing_evidence: list[str] = Field(default_factory=list)

    errors: list[str] = Field(default_factory=list)
