
from datetime import datetime
from uuid import uuid4
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TemporalRelationship(BaseModel):
    """Source-timestamped ordering with distinct evidence for cause and effect."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    cause: str = Field(min_length=1)
    effect: str = Field(min_length=1)
    cause_event_id: str = Field(min_length=1)
    effect_event_id: str = Field(min_length=1)
    cause_evidence_ids: list[str] = Field(min_length=1)
    effect_evidence_ids: list[str] = Field(min_length=1)
    cause_event_time: datetime
    effect_event_time: datetime
    cause_collected_at: datetime
    effect_collected_at: datetime
    cause_timestamp_provenance: str = Field(min_length=1)
    effect_timestamp_provenance: str = Field(min_length=1)
    cause_uncertainty_seconds: float = Field(default=0.0, ge=0.0)
    effect_uncertainty_seconds: float = Field(default=0.0, ge=0.0)
    relationship_type: str = Field(default="causal", min_length=1, max_length=80)

    @field_validator(
        "cause_event_time",
        "effect_event_time",
        "cause_collected_at",
        "effect_collected_at",
    )
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Temporal proof timestamps must include a timezone.")
        return value

    @field_validator("cause_event_id", "effect_event_id", "cause_timestamp_provenance", "effect_timestamp_provenance")
    @classmethod
    def reject_blank_source_values(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Temporal proof source fields cannot be blank.")
        return value

    @model_validator(mode="after")
    def require_distinct_cause_and_effect_sources(self) -> "TemporalRelationship":
        if self.cause_event_id == self.effect_event_id:
            raise ValueError("Cause and effect must have distinct source events.")
        if set(self.cause_evidence_ids) & set(self.effect_evidence_ids):
            raise ValueError("Cause and effect evidence sets must be distinct.")
        if self.cause_event_id not in self.cause_evidence_ids:
            raise ValueError("Cause event must belong to cause evidence.")
        if self.effect_event_id not in self.effect_evidence_ids:
            raise ValueError("Effect event must belong to effect evidence.")
        return self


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
    temporal_relationships: list[TemporalRelationship] = Field(default_factory=list)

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

        claim_ids_set = set(claim_ids)
        relationship_ids = [item.claim_id for item in self.temporal_relationships]
        if len(relationship_ids) != len(set(relationship_ids)):
            raise ValueError("Each claim can have at most one temporal relationship.")
        claims_by_id = {claim.claim_id: claim for claim in self.claims}
        for relationship in self.temporal_relationships:
            if relationship.claim_id not in claim_ids_set:
                raise ValueError("Temporal relationship references an unknown claim.")
            evidence_ids = set(claims_by_id[relationship.claim_id].evidence_ids)
            if not set(relationship.cause_evidence_ids + relationship.effect_evidence_ids) <= evidence_ids:
                raise ValueError("Temporal relationship evidence must be part of its causal claim.")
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
