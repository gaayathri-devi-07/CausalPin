
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EvidenceRecord(BaseModel):
    """
    Represents one piece of evidence collected
    during a CausalPin incident investigation.
    """

    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    incident_id: str = Field(
        min_length=1
    )

    source_type: str = Field(
        min_length=1
    )

    source_reference: str = Field(
        min_length=1
    )

    event_time: datetime

    collected_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    content: str

    trust_status: str = "untrusted"

    content_hash: str = Field(
        min_length=64,
        max_length=64
    )

    @field_validator("incident_id", "source_type", "source_reference")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")

        return value

    @field_validator("event_time", "collected_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must include a timezone.")

        return value

    @field_validator("trust_status")
    @classmethod
    def validate_trust_status(cls, value: str) -> str:
        allowed_statuses = {
            "untrusted",
            "trusted",
            "suspicious",
            "verified",
        }

        if value not in allowed_statuses:
            raise ValueError("Invalid evidence trust status.")

        return value
