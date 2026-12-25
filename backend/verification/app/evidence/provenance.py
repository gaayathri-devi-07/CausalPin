
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator


class EvidenceProvenance(BaseModel):
    """
    Records the origin and collection history of evidence.
    """

    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1)

    source_type: str = Field(min_length=1)

    source_reference: str = Field(min_length=1)

    collection_method: str = Field(min_length=1)

    collector_identity: str = Field(min_length=1)

    collected_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    source_timestamp: datetime

    source_metadata: dict = Field(default_factory=dict)

    @field_validator(
        "evidence_id",
        "source_type",
        "source_reference",
        "collection_method",
        "collector_identity",
    )
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")

        return value

    @field_validator("collected_at", "source_timestamp")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must include a timezone.")

        return value
