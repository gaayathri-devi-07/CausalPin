
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DiagnosisReport(BaseModel):
    """
    Structured final diagnosis report for a CausalPin incident.
    """

    model_config = ConfigDict(extra="forbid")

    report_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)

    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    investigation_mode: Literal["live", "replay"]

    diagnosis_status: Literal[
        "verified",
        "rejected",
        "partially_verified",
        "requires_human_review",
    ]

    summary: str = Field(min_length=1)

    root_cause: str | None = None

    causal_claims: list[dict[str, Any]] = Field(
        default_factory=list
    )

    evidence_ids: list[str] = Field(
        default_factory=list
    )

    proof_result: dict[str, Any]

    warnings: list[str] = Field(
        default_factory=list
    )

    @field_validator("report_id", "incident_id", "summary")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("generated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Report timestamp must include a timezone."
            )
        return value
