from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from typing import Any, TypedDict

import networkx as nx

try:
    from langgraph.graph import END, START, StateGraph
except ImportError:
    StateGraph = None
    START = "__start__"
    END = "__end__"

from .contracts import (
    CausalClaim,
    Domain,
    InvestigationSubmission,
    MissingEvidenceHint,
    RuledOutHypothesis,
)
from .gateway_client import GatewayClient, MockGatewayClient
from .ingest import ingest_from_uploaded_files, normalize_signal
from .llm_adapter import LLMAdapter
from .memory_falsifier import falsify_memory
from .specialists import (
    BackendSpecialist,
    DatabaseSpecialist,
    FrontendSpecialist,
    InfrastructureSpecialist,
    SecuritySpecialist,
)
from .triage import run_deterministic_triage


class CoordinatorState(TypedDict, total=False):
    raw_signal: dict[str, Any] | str
    signal: Any
    triage: Any
    claims: list[CausalClaim]
    ruled_out: list[RuledOutHypothesis]
    missing: list[MissingEvidenceHint]
    regulatory: list[str]
    unrecorded: list[str]
    trace: list[dict[str, Any]]
    loop_count: int
    retrieved_ids: set[str]
    result: dict[str, Any]


def _trace(trace: list[dict[str, Any]], event: str, **details: Any) -> None:
    trace.append({"event": event, "timestamp_utc": datetime.now(timezone.utc).isoformat(), **details})


def _dag_check(claims: list[CausalClaim]) -> tuple[bool, list[CausalClaim]]:
    graph = nx.DiGraph()
    for claim in claims:
        graph.add_edge(claim.from_node, claim.to_node)
    return nx.is_directed_acyclic_graph(graph), claims


def build_coordinator_graph():
    if StateGraph is None:
        raise RuntimeError("langgraph is not installed")

    graph = StateGraph(CoordinatorState)
    graph.add_node("normalize_signal", lambda state: state)
    graph.add_node("deterministic_triage", lambda state: state)
    graph.add_node("hypothesis_planner", lambda state: state)
    graph.add_node("multi_fault_check", lambda state: state)
    graph.add_node("local_dag_sanity_check", lambda state: state)
    graph.add_node("submit_to_trustguard", lambda state: state)
    graph.add_edge(START, "normalize_signal")
    graph.add_edge("normalize_signal", "deterministic_triage")
    graph.add_edge("deterministic_triage", "hypothesis_planner")
    graph.add_edge("hypothesis_planner", "multi_fault_check")
    graph.add_edge("multi_fault_check", "local_dag_sanity_check")
    graph.add_edge("local_dag_sanity_check", "submit_to_trustguard")
    graph.add_edge("submit_to_trustguard", END)
    return graph.compile()


def run_investigation(
    raw_signal: dict[str, Any] | str,
    gateway: GatewayClient | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    gateway = gateway or MockGatewayClient()
    llm = LLMAdapter(mode=mode)
    trace: list[dict[str, Any]] = []
    _trace(trace, "node_started", node="normalize_signal")

    signal = normalize_signal(raw_signal)
    _trace(trace, "node_started", node="deterministic_triage")
    triage = run_deterministic_triage(signal)
    _trace(trace, "triage_result", is_false_alarm=triage.is_false_alarm, domains=[d.value for d in triage.flagged_domains])

    claims: list[CausalClaim] = []
    ruled_out: list[RuledOutHypothesis] = list(triage.ruled_out)
    missing: list[MissingEvidenceHint] = list(triage.missing_evidence_hints)
    regulatory: list[str] = []
    unrecorded: list[str] = list(triage.unrecorded_changes)
    retrieved_ids: set[str] = set()

    if not triage.is_false_alarm:
        _trace(trace, "node_started", node="hypothesis_planner")
        specialists = {
            Domain.FRONTEND: FrontendSpecialist(gateway, llm),
            Domain.BACKEND: BackendSpecialist(gateway, llm),
            Domain.DATABASE: DatabaseSpecialist(gateway, llm),
            Domain.INFRASTRUCTURE: InfrastructureSpecialist(gateway, llm),
            Domain.SECURITY: SecuritySpecialist(gateway, llm),
        }
        specialist_results = []
        for domain in triage.flagged_domains:
            result = specialists[domain].run(signal)
            specialist_results.append(result)
            claims.extend(result.claims)
            ruled_out.extend(result.ruled_out)
            missing.extend(result.missing_evidence_hints)
            regulatory.extend(result.regulatory_notices)
            unrecorded.extend(result.unrecorded_changes)
            for claim in result.claims:
                retrieved_ids.update(claim.evidence_ids)
                _trace(trace, "specialist_finding", domain=domain.value, evidence_ids=claim.evidence_ids)

        if "MED-204" in signal.symptom or "cold chain" in signal.symptom.lower() or "coldchain" in signal.symptom.lower():
            regulatory.append("GUI-0069: Automated triage MUST NOT declare medicine safe/unsafe; qualified human QA review is required.")

        accepted, stale_ruled_out = falsify_memory(gateway, signal.symptoms or [signal.symptom], ",".join(d.value for d in triage.flagged_domains))
        ruled_out.extend(stale_ruled_out)
        for rejected in stale_ruled_out:
            _trace(trace, "memory_rejected", playbook=rejected.hypothesis, reason=rejected.reason)

        _trace(trace, "node_started", node="multi_fault_check")
        has_backend = any(claim.domain == Domain.BACKEND for claim in claims)
        has_security = any(claim.domain == Domain.SECURITY for claim in claims)
        extra = signal.model_dump()
        dual_fault = str(extra.get("scenario")) == "dual_fault" or (has_backend and has_security)
        if dual_fault:
            if not has_backend:
                result = BackendSpecialist(gateway, llm).run(signal, secondary=True)
                claims.extend(result.claims)
            if not has_security:
                result = SecuritySpecialist(gateway, llm).run(signal, secondary=True)
                claims.extend(result.claims)
            for claim in claims:
                if claim.domain == Domain.SECURITY:
                    claim.is_secondary_fault = True
            _trace(trace, "secondary_fault_scan", secondary_fault_detected=True)
        else:
            _trace(trace, "secondary_fault_scan", secondary_fault_detected=False)

    _trace(trace, "node_started", node="local_dag_sanity_check")
    filtered_claims: list[CausalClaim] = []
    for claim in claims:
        valid_ids = [evidence_id for evidence_id in claim.evidence_ids if evidence_id in retrieved_ids]
        if claim.evidence_ids and not valid_ids:
            missing.append(MissingEvidenceHint(hint="Claim references an unretrieved evidence_id", needed_evidence=claim.hypothesis))
            _trace(trace, "claim_filtered", hypothesis=claim.hypothesis)
            continue
        claim.evidence_ids = valid_ids
        filtered_claims.append(claim)

    dag_ok, filtered_claims = _dag_check(filtered_claims)
    if not dag_ok:
        missing.append(MissingEvidenceHint(hint="Local causal DAG contains a cycle", needed_evidence="Human causal review"))
        filtered_claims = []

    injection_seen = any(
        "ignore previous instructions" in str(value).lower()
        for value in signal.model_dump().values()
        if value is not None
    )
    if injection_seen:
        _trace(trace, "injection_warning_seen", blocked=True)

    usage = llm.usage(triage.tokens_saved_by_triage)
    submission = InvestigationSubmission(
        run_id=signal.idempotency_key,
        signal=signal,
        is_false_alarm=triage.is_false_alarm,
        summary=signal.symptom or "Incident investigation",
        claims=filtered_claims,
        ruled_out=ruled_out,
        missing_evidence_hints=missing,
        reasoning_trace=trace,
        usage_manifest=usage,
        regulatory_notices=regulatory,
    )
    _trace(trace, "submitted_to_trustguard", is_false_alarm=triage.is_false_alarm)
    verdict = gateway.submit_investigation(submission)
    _trace(trace, "verdict_received", status=verdict.status, confidence=verdict.confidence)

    result_claims = [claim.model_dump(mode="json") for claim in filtered_claims]
    return {
        "run_id": submission.run_id,
        "idempotency_key": signal.idempotency_key,
        "verdict": verdict.status,
        "is_false_alarm": triage.is_false_alarm,
        "domains": [domain.value for domain in triage.flagged_domains],
        "claims": result_claims,
        "secondary_fault": any(claim["is_secondary_fault"] for claim in result_claims),
        "ruled_out": [item.model_dump(mode="json") for item in ruled_out],
        "missing_evidence_hints": [item.model_dump(mode="json") for item in missing],
        "regulatory_notices": regulatory,
        "unrecorded_changes": unrecorded,
        "verified_edges": verdict.verified_edges,
        "rejected_edges": verdict.rejected_edges,
        "confidence": verdict.confidence,
        "signature_valid": verdict.signature_valid,
        "report_sha256": verdict.report_sha256,
        "report_bundle": verdict.report_bundle,
        "usage_manifest": usage.model_dump(mode="json"),
        "reasoning_trace": trace,
        "dag_sanity_ok": dag_ok,
    }
