from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Domain(str, Enum):
    FRONTEND = "frontend"
    BACKEND = "backend"
    DATABASE = "database"
    INFRASTRUCTURE = "infrastructure"
    SECURITY = "security"


class FailureClass(str, Enum):
    FRAMEWORK_APPLICATION_DEFECT = "framework_application_defect"
    API_FAILURE = "api_failure"
    SQL_TRANSFORMATION_ERROR = "sql_transformation_error"
    SCHEMA_CONTRACT_CHANGE = "schema_contract_change"
    DATA_PIPELINE_FAILURE = "data_pipeline_failure"
    GCP_DEGRADATION_CONFIG = "gcp_degradation_config"
    INFRASTRUCTURE_CONFIG_CHANGE = "infrastructure_config_change"
    UNRECORDED_CONSOLE_EDIT = "unrecorded_console_edit"
    AUTH_PERMISSION_CONNECTIVITY = "auth_permission_connectivity"
    SEMANTIC_DRIFT = "semantic_drift"


DOMAIN_FAILURE_CLASSES: dict[Domain, tuple[FailureClass, ...]] = {
    Domain.FRONTEND: (FailureClass.FRAMEWORK_APPLICATION_DEFECT,),
    Domain.BACKEND: (FailureClass.FRAMEWORK_APPLICATION_DEFECT, FailureClass.API_FAILURE),
    Domain.DATABASE: (
        FailureClass.SQL_TRANSFORMATION_ERROR,
        FailureClass.SCHEMA_CONTRACT_CHANGE,
        FailureClass.DATA_PIPELINE_FAILURE,
        FailureClass.SEMANTIC_DRIFT,
    ),
    Domain.INFRASTRUCTURE: (
        FailureClass.DATA_PIPELINE_FAILURE,
        FailureClass.GCP_DEGRADATION_CONFIG,
        FailureClass.INFRASTRUCTURE_CONFIG_CHANGE,
        FailureClass.UNRECORDED_CONSOLE_EDIT,
    ),
    Domain.SECURITY: (FailureClass.AUTH_PERMISSION_CONNECTIVITY,),
}


class NormalizedSignal(BaseModel):
    model_config = ConfigDict(extra="allow")
    service: str = "unknown"
    metric: str = "unknown"
    symptom: str = ""
    symptoms: list[str] = Field(default_factory=list)
    timestamp_utc: datetime | None = None
    window_start: datetime | None = None
    window_end: datetime | None = None
    clock_gap: bool = False
    idempotency_key: str = ""
    raw_payload: str = ""


class TriageResult(BaseModel):
    is_false_alarm: bool = False
    flagged_domains: list[Domain] = Field(default_factory=list)
    failure_classes: list[FailureClass] = Field(default_factory=list)
    missing_evidence_hints: list["MissingEvidenceHint"] = Field(default_factory=list)
    ruled_out: list["RuledOutHypothesis"] = Field(default_factory=list)
    unrecorded_changes: list[str] = Field(default_factory=list)
    tokens_saved_by_triage: int = 0
    tokens_in: int = 0
    tokens_out: int = 0


class EvidenceResponse(BaseModel):
    evidence_id: str
    source_ref: str
    timestamp_utc: datetime
    redacted_content: str
    source_event_id: str | None = None
    collected_at: datetime | None = None
    timestamp_source: str = "unknown"
    timestamp_uncertainty_seconds: float = Field(default=0.0, ge=0.0)
    injection_flagged: bool = False
    redaction_counts: dict[str, int] = Field(default_factory=dict)
    status: str
    missing_reason: str | None = None

    @field_validator("timestamp_utc", "collected_at")
    @classmethod
    def validate_optional_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Evidence timestamps must include a timezone.")
        return value


class EvidenceObservation(BaseModel):
    evidence_ids: list[str] = Field(min_length=1)
    observation: str = Field(min_length=1, max_length=1200)
    observation_type: Literal[
        "supporting", "contradictory", "context", "missing"
    ] = "supporting"


class ProposedCausalRelationship(BaseModel):
    cause: str = Field(min_length=1, max_length=300)
    effect: str = Field(min_length=1, max_length=300)
    cause_evidence_ids: list[str] = Field(min_length=1)
    effect_evidence_ids: list[str] = Field(min_length=1)
    relationship_type: str = Field(default="causal", min_length=1, max_length=80)


class CandidateRootCause(BaseModel):
    hypothesis: str = Field(min_length=1, max_length=800)
    evidence_ids: list[str] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    is_secondary_fault: bool = False
    causal_relationships: list[ProposedCausalRelationship] = Field(default_factory=list)


class SpecialistResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    specialist_id: str = Field(min_length=1)
    status: Literal["findings", "insufficient_evidence", "no_findings"]
    suspicious_clues: list[str] = Field(default_factory=list, max_length=20)
    observations: list[EvidenceObservation] = Field(default_factory=list, max_length=30)
    candidate_root_causes: list[CandidateRootCause] = Field(default_factory=list, max_length=10)
    alternative_hypotheses: list[str] = Field(default_factory=list, max_length=20)
    contradictory_evidence: list[EvidenceObservation] = Field(default_factory=list, max_length=20)
    missing_evidence: list[dict[str, str]] = Field(default_factory=list, max_length=20)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    next_evidence_requests: list[str] = Field(default_factory=list, max_length=20)
    requires_human_review: bool = False


class SourceBackedCausalRelationship(BaseModel):
    claim_id: str = Field(min_length=1)
    cause: str = Field(min_length=1, max_length=300)
    effect: str = Field(min_length=1, max_length=300)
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
            raise ValueError("Causal timestamps must include a timezone.")
        return value


class SpecialistFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    specialist_id: str
    specialist_name: str
    domain: Domain = Domain.BACKEND
    failure_class: FailureClass = FailureClass.API_FAILURE
    is_secondary_fault: bool = False
    run_id: str
    activation_reason: str
    status: Literal["findings", "insufficient_evidence", "no_findings", "failed", "timed_out"]
    suspicious_clues: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    observations: list[EvidenceObservation] = Field(default_factory=list)
    candidate_root_causes: list[CandidateRootCause] = Field(default_factory=list)
    alternative_hypotheses: list[str] = Field(default_factory=list)
    contradictory_evidence: list[EvidenceObservation] = Field(default_factory=list)
    missing_evidence: list[dict[str, str]] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    causal_relationships: list[SourceBackedCausalRelationship] = Field(default_factory=list)
    next_evidence_requests: list[str] = Field(default_factory=list)
    requires_human_review: bool = False
    execution_latency_ms: int = Field(default=0, ge=0)
    provider: str = "replay"
    model_name: str = "deterministic-fixture"
    model_calls: int = Field(default=0, ge=0)
    model_output_rejected: bool = False
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cached_tokens: int = Field(default=0, ge=0)
    retry_count: int = Field(default=0, ge=0)
    estimated_cost_usd: float | None = Field(default=None, ge=0.0)
    cost_basis: Literal["actual", "estimated", "unavailable", "none"] = "none"
    error_details: str | None = None


class MemoryPlaybook(BaseModel):
    playbook_id: str
    precondition: str
    falsifier_tool: str
    falsifier_params: dict[str, Any] = Field(default_factory=dict)
    last_verified_at: datetime | None = None


class CausalClaim(BaseModel):
    claim_id: str = ""
    from_node: str
    to_node: str
    domain: Domain
    failure_class: FailureClass
    hypothesis: str
    evidence_ids: list[str] = Field(default_factory=list)
    cause_ts: datetime
    effect_ts: datetime
    is_secondary_fault: bool = False
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    specialist_id: str | None = None
    causal_relationships: list[SourceBackedCausalRelationship] = Field(default_factory=list)


class RuledOutHypothesis(BaseModel):
    hypothesis: str
    rejected_by_evidence_ids: list[str] = Field(default_factory=list)
    reason: str


class MissingEvidenceHint(BaseModel):
    hint: str
    needed_evidence: str
    source_ref: str | None = None


class SpecialistResult(BaseModel):
    domain: Domain
    claims: list[CausalClaim] = Field(default_factory=list)
    ruled_out: list[RuledOutHypothesis] = Field(default_factory=list)
    missing_evidence_hints: list[MissingEvidenceHint] = Field(default_factory=list)
    regulatory_notices: list[str] = Field(default_factory=list)
    unrecorded_changes: list[str] = Field(default_factory=list)


class UsageManifest(BaseModel):
    exact_mode: str
    model_version: str
    prompt_sha256: str
    provider: str = "replay"
    seed: int = 42
    temperature: float = 0.0
    tokens_in: int | None = 0
    tokens_out: int | None = 0
    cached_tokens: int = 0
    tool_calls: int = 0
    external_model_calls: int = 0
    attempted_model_requests: int = 0
    successful_model_requests: int = 0
    failed_model_requests: int = 0
    rejected_model_outputs: int = 0
    attempted_provider_requests: int = 0
    successful_provider_responses: int = 0
    failed_provider_requests: int = 0
    retry_count: int = 0
    latency_ms: int = 0
    triage_latency_ms: int = 0
    routing_latency_ms: int = 0
    specialist_fanout_latency_ms: int = 0
    max_concurrent_specialists: int = 0
    evidence_retrieval_latency_ms: int = 0
    coordinator_latency_ms: int = 0
    verification_latency_ms: int = 0
    sequential_estimate_latency_ms: int | None = None
    tokens_saved_by_triage: int = 0
    estimated_cost_usd: float | None = None
    usage_basis: Literal["actual", "estimated", "replay", "unavailable"] = "replay"
    pricing_source: str | None = None
    cost_basis: Literal["actual", "estimated", "unavailable", "none"] = "none"
    external_services: list[str] = Field(default_factory=list)


class InvestigationSubmission(BaseModel):
    run_id: str
    signal: NormalizedSignal
    is_false_alarm: bool
    summary: str
    claims: list[CausalClaim]
    ruled_out: list[RuledOutHypothesis]
    missing_evidence_hints: list[MissingEvidenceHint]
    reasoning_trace: list[dict[str, Any]]
    usage_manifest: UsageManifest
    regulatory_notices: list[str] = Field(default_factory=list)
    specialist_findings: list[SpecialistFinding] = Field(default_factory=list)
    causal_relationships: list[SourceBackedCausalRelationship] = Field(default_factory=list)
    human_review_required: bool = False


class VerifiedResult(BaseModel):
    status: str
    verified_edges: list[list[str]] = Field(default_factory=list)
    rejected_edges: list[list[str]] = Field(default_factory=list)
    missing_evidence_cards: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float
    signature_valid: bool = False
    report_sha256: str = ""
    report_bundle: dict[str, Any] | None = None
    temporal_errors: list[str] = Field(default_factory=list)


TriageResult.model_rebuild()

