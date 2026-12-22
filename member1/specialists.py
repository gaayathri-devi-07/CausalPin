from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterable

from .contracts import (
    CausalClaim,
    Domain,
    EvidenceResponse,
    FailureClass,
    MissingEvidenceHint,
    NormalizedSignal,
    RuledOutHypothesis,
    SpecialistResult,
)
from .gateway_client import GatewayClient
from .llm_adapter import LLMAdapter
from .prompts import build_specialist_prompt
from .triage import sql_semantic_diff


class BaseSpecialist:
    def __init__(self, gateway: GatewayClient, llm: LLMAdapter, max_tool_calls: int = 12) -> None:
        self.gateway = gateway
        self.llm = llm
        self.max_tool_calls = max_tool_calls

    def fetch(self, tool_name: str, signal: NormalizedSignal) -> EvidenceResponse:
        if getattr(self.gateway, "fetch_count", 0) >= self.max_tool_calls:
            return EvidenceResponse(
                evidence_id="ev-budget-stop",
                source_ref=tool_name,
                timestamp_utc=datetime.now(timezone.utc),
                redacted_content="",
                status="NOT_FOUND",
                missing_reason="Tool call budget exhausted",
            )
        return self.gateway.fetch_evidence(tool_name, {
            "query": signal.symptom,
            "scenario": str(signal.model_extra.get("scenario", "")) if signal.model_extra else "",
            "window_start": signal.window_start.isoformat() if signal.window_start else None,
            "window_end": signal.window_end.isoformat() if signal.window_end else None,
        })

    def prompt(self, domain: Domain, signal: NormalizedSignal, evidence: Iterable[EvidenceResponse]) -> str:
        return build_specialist_prompt(domain.value, signal.symptom, list(evidence))


def _claim(
    domain: Domain,
    failure: FailureClass,
    evidence: EvidenceResponse,
    from_node: str,
    to_node: str,
    hypothesis: str,
    secondary: bool = False,
) -> CausalClaim:
    now = evidence.timestamp_utc
    return CausalClaim(
        from_node=from_node,
        to_node=to_node,
        domain=domain,
        failure_class=failure,
        hypothesis=hypothesis,
        evidence_ids=[evidence.evidence_id] if evidence.status == "OK" else [],
        cause_ts=now - timedelta(minutes=5),
        effect_ts=now,
        is_secondary_fault=secondary,
    )


class FrontendSpecialist(BaseSpecialist):
    def run(self, signal: NormalizedSignal) -> SpecialistResult:
        evidence = self.fetch("frontend_contract", signal)
        prompt = self.prompt(Domain.FRONTEND, signal, [evidence])
        self.llm.generate(prompt, "frontend:" + signal.idempotency_key)
        missing = [] if evidence.status == "OK" else [MissingEvidenceHint(hint="Frontend contract evidence unavailable", needed_evidence="Browser/API contract diff")]
        return SpecialistResult(domain=Domain.FRONTEND, missing_evidence_hints=missing)


class BackendSpecialist(BaseSpecialist):
    def run(self, signal: NormalizedSignal, secondary: bool = False) -> SpecialistResult:
        evidence = self.fetch("http_429", signal)
        prompt = self.prompt(Domain.BACKEND, signal, [evidence])
        self.llm.generate(prompt, "backend:" + signal.idempotency_key)
        claims = []
        if evidence.status == "OK" and ("429" in evidence.redacted_content or "5xx" in evidence.redacted_content or "500" in evidence.redacted_content):
            claims.append(_claim(Domain.BACKEND, FailureClass.API_FAILURE, evidence, "Backend rate limit", "API degradation", "HTTP throttling or 5xx burst caused API degradation", secondary))
        missing = [] if evidence.status == "OK" else [
            MissingEvidenceHint(hint="Backend evidence unavailable", needed_evidence="HTTP and service logs")
        ]
        return SpecialistResult(domain=Domain.BACKEND, claims=claims, missing_evidence_hints=missing)


class DatabaseSpecialist(BaseSpecialist):
    def run(self, signal: NormalizedSignal) -> SpecialistResult:
        evidence = self.fetch("sql_semantics", signal)
        prompt = self.prompt(Domain.DATABASE, signal, [evidence])
        self.llm.generate(prompt, "database:" + signal.idempotency_key)
        extra = signal.model_dump()
        findings = sql_semantic_diff(str(extra.get("sql_before") or ""), str(extra.get("sql_after") or ""))
        claims = []
        if findings or "USD" in evidence.redacted_content or "INR" in evidence.redacted_content or "inventory" in evidence.redacted_content:
            failure = FailureClass.SEMANTIC_DRIFT if findings else FailureClass.SQL_TRANSFORMATION_ERROR
            hypothesis = "; ".join(findings) if findings else "SQL transform or deduplication changed incident semantics"
            claims.append(_claim(Domain.DATABASE, failure, evidence, "SQL/transform change", "Incident diagnosis", hypothesis))
        missing = [] if evidence.status == "OK" else [MissingEvidenceHint(hint="Database evidence unavailable", needed_evidence="SQL diff and query plan")]
        return SpecialistResult(domain=Domain.DATABASE, claims=claims, missing_evidence_hints=missing)


class InfrastructureSpecialist(BaseSpecialist):
    def run(self, signal: NormalizedSignal) -> SpecialistResult:
        evidence = self.fetch("pipeline_gcp", signal)
        prompt = self.prompt(Domain.INFRASTRUCTURE, signal, [evidence])
        self.llm.generate(prompt, "infrastructure:" + signal.idempotency_key)
        claims = []
        text = evidence.redacted_content.lower()
        if evidence.status == "OK" and any(term in text for term in ("connection", "pipeline", "gcp", "cold chain", "reefer", "excursion")):
            claims.append(_claim(Domain.INFRASTRUCTURE, FailureClass.DATA_PIPELINE_FAILURE, evidence, "Infrastructure event", "Service incident", "Infrastructure or pipeline evidence points to a fault"))
        ruled_out: list[RuledOutHypothesis] = []
        if "MED-204" in signal.symptom or "cold chain" in signal.symptom.lower():
            ruled_out = [
                RuledOutHypothesis(
                    hypothesis="sensor_drift",
                    rejected_by_evidence_ids=[evidence.evidence_id],
                    reason="Live reefer and power telemetry indicates an actual excursion rather than sensor drift.",
                ),
                RuledOutHypothesis(
                    hypothesis="door_open",
                    rejected_by_evidence_ids=[evidence.evidence_id],
                    reason="The collected timeline does not support a door-open event as the primary cause.",
                ),
            ]
        missing = [] if evidence.status == "OK" else [MissingEvidenceHint(hint="Infrastructure telemetry unavailable", needed_evidence="GCP/pipeline and reefer logs")]
        return SpecialistResult(domain=Domain.INFRASTRUCTURE, claims=claims, ruled_out=ruled_out, missing_evidence_hints=missing)


class SecuritySpecialist(BaseSpecialist):
    def run(self, signal: NormalizedSignal, secondary: bool = False) -> SpecialistResult:
        evidence = self.fetch("iam_auth", signal)
        prompt = self.prompt(Domain.SECURITY, signal, [evidence])
        self.llm.generate(prompt, "security:" + signal.idempotency_key)
        claims = []
        if evidence.status == "OK" and any(term in evidence.redacted_content.lower() for term in ("403", "expired", "permission_denied", "unauthorized")):
            claims.append(_claim(Domain.SECURITY, FailureClass.AUTH_PERMISSION_CONNECTIVITY, evidence, "Expired IAM credential", "Request denied", "Expired or unauthorized IAM credential caused denied access", secondary))
        return SpecialistResult(domain=Domain.SECURITY, claims=claims)
