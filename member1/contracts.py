from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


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
    injection_flagged: bool = False
    redaction_counts: dict[str, int] = Field(default_factory=dict)
    status: str
    missing_reason: str | None = None


class MemoryPlaybook(BaseModel):
    playbook_id: str
    precondition: str
    falsifier_tool: str
    falsifier_params: dict[str, Any] = Field(default_factory=dict)
    last_verified_at: datetime | None = None


class CausalClaim(BaseModel):
    from_node: str
    to_node: str
    domain: Domain
    failure_class: FailureClass
    hypothesis: str
    evidence_ids: list[str] = Field(default_factory=list)
    cause_ts: datetime
    effect_ts: datetime
    is_secondary_fault: bool = False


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
    seed: int = 42
    temperature: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    tool_calls: int = 0
    latency_ms: int = 0
    tokens_saved_by_triage: int = 0
    estimated_cost_usd: float = 0.0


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


class VerifiedResult(BaseModel):
    status: str
    verified_edges: list[list[str]] = Field(default_factory=list)
    rejected_edges: list[list[str]] = Field(default_factory=list)
    missing_evidence_cards: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float
    signature_valid: bool = False
    report_sha256: str = ""
    report_bundle: dict[str, Any] | None = None


TriageResult.model_rebuild()

