from __future__ import annotations

import asyncio
import hashlib
import os
import time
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
    NormalizedSignal,
    RuledOutHypothesis,
    SourceBackedCausalRelationship,
    SpecialistFinding,
    TriageResult,
)
from .gateway_client import GatewayClient, MockGatewayClient
from .ingest import normalize_signal
from .llm_adapter import LLMAdapter
from .memory_falsifier import falsify_memory
from .prompts import sanitize_untrusted_text
from .specialists import SpecialistAgent, build_specialist_agents
from .triage import run_deterministic_triage


class CoordinatorState(TypedDict, total=False):
    raw_signal: dict[str, Any] | str
    signal: NormalizedSignal
    triage: TriageResult
    agents: list[SpecialistAgent]
    findings: list[SpecialistFinding]
    claims: list[CausalClaim]
    ruled_out: list[RuledOutHypothesis]
    missing: list[MissingEvidenceHint]
    regulatory: list[str]
    unrecorded: list[str]
    trace: list[dict[str, Any]]
    retrieved_ids: set[str]
    timings: dict[str, int]
    started_at_monotonic: float
    max_concurrent_specialists: int
    result: dict[str, Any]


def _trace(state: CoordinatorState, event: str, **details: Any) -> None:
    state.setdefault("trace", []).append({
        "event": event,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        **details,
    })


def _dag_check(claims: list[CausalClaim]) -> tuple[bool, list[CausalClaim]]:
    graph = nx.DiGraph()
    graph.add_edges_from((claim.from_node, claim.to_node) for claim in claims)
    return nx.is_directed_acyclic_graph(graph), claims


def _relationship_claim(
    finding: SpecialistFinding,
    hypothesis: str,
    confidence: float,
    evidence_ids: list[str],
    relationship: SourceBackedCausalRelationship,
    run_id: str,
) -> CausalClaim:
    cause = relationship.model_dump()
    claim_id = hashlib.sha256(
        f"{run_id}|{finding.specialist_id}|{hypothesis}|{cause['cause_event_id']}|{cause['effect_event_id']}".encode()
    ).hexdigest()[:32]
    source_relationship = relationship.model_copy(update={"claim_id": claim_id})
    return CausalClaim(
        claim_id=claim_id,
        from_node=source_relationship.cause,
        to_node=source_relationship.effect,
        domain=finding.domain,
        failure_class=finding.failure_class,
        hypothesis=hypothesis,
        evidence_ids=list(dict.fromkeys(evidence_ids)),
        cause_ts=source_relationship.cause_event_time,
        effect_ts=source_relationship.effect_event_time,
        is_secondary_fault=finding.is_secondary_fault,
        confidence=confidence,
        specialist_id=finding.specialist_id,
        causal_relationships=[source_relationship],
    )


def build_coordinator_graph(
    gateway: GatewayClient | None = None,
    mode: str | None = None,
    *,
    llm: LLMAdapter | None = None,
) -> Any:
    if StateGraph is None:
        raise RuntimeError("langgraph is not installed")

    active_gateway = gateway or MockGatewayClient()
    adapter = llm or LLMAdapter(mode=mode)
    if adapter.mode != "replay" and getattr(active_gateway, "evidence_mode", "replay") not in {"live", "ollama", "observed"}:
        raise ValueError("Observed, live, and Ollama modes require a gateway configured for live evidence.")
    graph = StateGraph(CoordinatorState)

    async def normalize_node(state: CoordinatorState) -> dict[str, Any]:
        _trace(state, "node_started", node="normalize_signal")
        signal = normalize_signal(state["raw_signal"])
        return {"signal": signal, "trace": state["trace"]}

    async def triage_node(state: CoordinatorState) -> dict[str, Any]:
        _trace(state, "node_started", node="deterministic_triage")
        started = time.monotonic()
        triage = run_deterministic_triage(state["signal"])
        timings = dict(state.get("timings", {}))
        timings["triage_latency_ms"] = round((time.monotonic() - started) * 1000)
        _trace(
            state,
            "triage_result",
            is_false_alarm=triage.is_false_alarm,
            domains=[domain.value for domain in triage.flagged_domains],
            failure_classes=[failure.value for failure in triage.failure_classes],
            false_alarm_basis=(
                "Input metric recovered and signal reports no downstream cascade; "
                "requires source verification before production closure"
                if triage.is_false_alarm else None
            ),
        )
        return {"triage": triage, "timings": timings, "trace": state["trace"]}

    async def planner_node(state: CoordinatorState) -> dict[str, Any]:
        _trace(state, "node_started", node="hypothesis_planner")
        agents = build_specialist_agents(state["signal"], state["triage"])
        _trace(state, "specialist_plan", specialist_ids=[agent.specialist_id for agent in agents])
        return {"agents": agents, "trace": state["trace"]}

    def route_after_triage(state: CoordinatorState) -> str:
        return "short_circuit" if state["triage"].is_false_alarm else "plan_specialists"

    def route_after_planning(state: CoordinatorState) -> str:
        return "fanout" if state.get("agents") else "join"

    async def specialist_fanout_node(state: CoordinatorState) -> dict[str, Any]:
        _trace(state, "node_started", node="specialist_fanout")
        concurrency = int(os.getenv("SPECIALIST_MAX_CONCURRENCY", "4"))
        if concurrency < 1:
            raise ValueError("SPECIALIST_MAX_CONCURRENCY must be a positive integer")
        semaphore = asyncio.Semaphore(concurrency)
        active_specialists = 0
        peak_concurrency = 0

        async def execute(agent: SpecialistAgent) -> SpecialistFinding:
            nonlocal active_specialists, peak_concurrency
            async with semaphore:
                active_specialists += 1
                peak_concurrency = max(peak_concurrency, active_specialists)
                _trace(state, "specialist_started", specialist_id=agent.specialist_id)
                try:
                    finding = await agent.run(
                        state["signal"],
                        active_gateway,
                        adapter,
                        str(getattr(active_gateway, "incident_id", state["signal"].idempotency_key)),
                    )
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    finding = SpecialistFinding(
                        specialist_id=agent.specialist_id,
                        specialist_name=agent.name,
                        domain=agent.domain,
                        failure_class=agent.failure_class,
                        is_secondary_fault=agent.secondary,
                        run_id=str(getattr(active_gateway, "incident_id", state["signal"].idempotency_key)),
                        activation_reason=agent.activation_reason,
                        status="failed",
                        missing_evidence=[{
                            "hint": "Specialist execution failed",
                            "needed_evidence": agent.evidence_tool,
                        }],
                        error_details=type(exc).__name__,
                    )
                    _trace(
                        state,
                        "specialist_failed",
                        specialist_id=agent.specialist_id,
                        error_type=type(exc).__name__,
                    )
                finally:
                    active_specialists -= 1
                _trace(
                    state,
                    "specialist_completed",
                    specialist_id=agent.specialist_id,
                    status=finding.status,
                    evidence_ids=finding.evidence_ids,
                )
                _trace(
                    state,
                    "evidence_retrieved",
                    specialist_id=agent.specialist_id,
                    approved_tools=list(agent.approved_evidence_tools),
                    evidence_ids=finding.evidence_ids,
                    missing_evidence=finding.missing_evidence,
                )
                return finding

        started = time.monotonic()
        findings = await asyncio.gather(*(execute(agent) for agent in state["agents"]))
        timings = dict(state.get("timings", {}))
        timings["specialist_fanout_latency_ms"] = round((time.monotonic() - started) * 1000)
        return {
            "findings": findings,
            "timings": timings,
            "trace": state["trace"],
            "max_concurrent_specialists": peak_concurrency,
        }

    async def multi_fault_node(state: CoordinatorState) -> dict[str, Any]:
        _trace(state, "node_started", node="multi_fault_check")
        claims: list[CausalClaim] = []
        ruled_out: list[RuledOutHypothesis] = list(state["triage"].ruled_out)
        missing: list[MissingEvidenceHint] = list(state["triage"].missing_evidence_hints)
        regulatory: list[str] = []
        unrecorded = list(state["triage"].unrecorded_changes)
        retrieved_ids: set[str] = set()
        findings: list[SpecialistFinding] = state.get("findings", [])

        for finding in findings:
            retrieved_ids.update(finding.evidence_ids)
            for item in finding.missing_evidence:
                missing.append(MissingEvidenceHint(
                    hint=item.get("hint", "Specialist could not verify a finding"),
                    needed_evidence=item.get("needed_evidence", finding.specialist_name),
                ))
            for alternative in finding.alternative_hypotheses:
                ruled_out.append(RuledOutHypothesis(
                    hypothesis=alternative,
                    rejected_by_evidence_ids=finding.evidence_ids,
                    reason="Collected source evidence contradicts this alternative hypothesis.",
                ))
            if finding.requires_human_review:
                regulatory.append(
                    "GUI-0069: Automated triage MUST NOT declare medicine safe/unsafe; qualified human QA review is required."
                )

            for candidate in finding.candidate_root_causes:
                supporting_ids = [item for item in candidate.evidence_ids if item in retrieved_ids]
                relationships = [
                    relation for relation in finding.causal_relationships
                    if set(relation.cause_evidence_ids + relation.effect_evidence_ids) <= set(supporting_ids)
                ]
                if not supporting_ids or not relationships:
                    missing.append(MissingEvidenceHint(
                        hint="Causal claim lacks a source-backed temporal relationship",
                        needed_evidence=f"Ordered source events for {candidate.hypothesis}",
                    ))
                    _trace(
                        state,
                        "claim_not_synthesized",
                        specialist_id=finding.specialist_id,
                        hypothesis=candidate.hypothesis,
                        reason="missing_evidence_or_temporal_order",
                    )
                    continue
                relation = relationships[0]
                claims.append(_relationship_claim(
                    finding,
                    candidate.hypothesis,
                    min(candidate.confidence, finding.confidence or candidate.confidence),
                    supporting_ids,
                    relation,
                    str(getattr(active_gateway, "incident_id", state["signal"].idempotency_key)),
                ))

        if (
            "MED-204" in state["signal"].symptom
            or "cold chain" in state["signal"].symptom.casefold()
            or "coldchain" in state["signal"].symptom.casefold()
        ) and not regulatory:
            regulatory.append(
                "GUI-0069: Automated triage MUST NOT declare medicine safe/unsafe; qualified human QA review is required."
            )

        if not findings and not state["triage"].is_false_alarm and not missing:
            missing.append(MissingEvidenceHint(
                hint="No specialist matched the incident signals",
                needed_evidence="Domain-specific incident telemetry",
            ))

        memory_ruled_out: list[RuledOutHypothesis] = []
        if not state["triage"].is_false_alarm:
            try:
                _, memory_ruled_out = falsify_memory(
                    active_gateway,
                    state["signal"].symptoms or [state["signal"].symptom],
                    ",".join(domain.value for domain in state["triage"].flagged_domains),
                )
            except (RuntimeError, ValueError):
                _trace(state, "memory_query_unavailable", status="failed")
        ruled_out.extend(memory_ruled_out)

        if any(finding.suspicious_clues for finding in findings) or any(
            "ignore previous instructions" in str(value).casefold()
            for value in state["signal"].model_dump().values()
            if value is not None
        ):
            _trace(state, "injection_warning_seen", blocked=True)

        backend_found = any(claim.domain == Domain.BACKEND for claim in claims)
        security_found = any(claim.domain == Domain.SECURITY for claim in claims)
        if backend_found and security_found:
            for claim in claims:
                if claim.domain == Domain.SECURITY:
                    claim.is_secondary_fault = True
        _trace(state, "secondary_fault_scan", secondary_fault_detected=backend_found and security_found)
        return {
            "claims": claims,
            "ruled_out": ruled_out,
            "missing": missing,
            "regulatory": list(dict.fromkeys(regulatory)),
            "unrecorded": unrecorded,
            "retrieved_ids": retrieved_ids,
            "trace": state["trace"],
        }

    async def dag_node(state: CoordinatorState) -> dict[str, Any]:
        _trace(state, "node_started", node="local_dag_sanity_check")
        accepted, claims = _dag_check(state.get("claims", []))
        missing = list(state.get("missing", []))
        if not accepted:
            missing.append(MissingEvidenceHint(
                hint="Local causal DAG contains a cycle",
                needed_evidence="Human causal review",
            ))
            claims = []
        _trace(state, "dag_validation", accepted=accepted, claim_count=len(claims))
        return {"claims": claims, "missing": missing, "dag_sanity_ok": accepted, "trace": state["trace"]}

    async def submit_node(state: CoordinatorState) -> dict[str, Any]:
        _trace(state, "node_started", node="submit_to_trustguard")
        signal = state["signal"]
        triage = state["triage"]
        run_id = str(getattr(active_gateway, "incident_id", signal.idempotency_key))
        findings: list[SpecialistFinding] = state.get("findings", [])
        timings = dict(state.get("timings", {}))
        timings["routing_latency_ms"] = 0
        timings["evidence_retrieval_latency_ms"] = sum(finding.execution_latency_ms for finding in findings)
        timings["sequential_estimate_latency_ms"] = sum(
            finding.execution_latency_ms for finding in findings
        )
        base_usage = adapter.usage_manifest()
        external_services: list[str] = []
        if adapter.mode in {"live", "observed"} and int(getattr(active_gateway, "fetch_count", 0)):
            external_services.append("TrustGuard read-only PostgreSQL gateway")
        if base_usage.external_model_calls:
            service_names = {
                "gemini": "Google Gemini API",
                "anthropic": "Anthropic API",
                "ollama": "Local Ollama",
            }
            external_services.append(service_names[adapter.provider])
        usage = base_usage.model_copy(update={
            "exact_mode": adapter.mode,
            "tool_calls": int(getattr(active_gateway, "fetch_count", 0)),
            "triage_latency_ms": timings.get("triage_latency_ms", 0),
            "routing_latency_ms": timings["routing_latency_ms"],
            "specialist_fanout_latency_ms": timings.get("specialist_fanout_latency_ms", 0),
            "max_concurrent_specialists": state.get("max_concurrent_specialists", 0),
            "rejected_model_outputs": sum(
                finding.model_output_rejected for finding in findings
            ),
            "evidence_retrieval_latency_ms": timings["evidence_retrieval_latency_ms"],
            "coordinator_latency_ms": round(
                (time.monotonic() - state.get("started_at_monotonic", time.monotonic())) * 1000
            ),
            "verification_latency_ms": 0,
            "sequential_estimate_latency_ms": timings["sequential_estimate_latency_ms"],
            "tokens_saved_by_triage": triage.tokens_saved_by_triage,
            "external_services": external_services,
        })
        submission = InvestigationSubmission(
            run_id=run_id,
            signal=signal,
            is_false_alarm=triage.is_false_alarm,
            summary=sanitize_untrusted_text(signal.symptom).sanitized_text or "Incident investigation",
            claims=state.get("claims", []),
            ruled_out=state.get("ruled_out", []),
            missing_evidence_hints=state.get("missing", []),
            reasoning_trace=state.get("trace", []),
            usage_manifest=usage,
            regulatory_notices=state.get("regulatory", []),
            specialist_findings=findings,
            causal_relationships=[
                relationship for claim in state.get("claims", [])
                for relationship in claim.causal_relationships
            ],
            human_review_required=bool(state.get("regulatory")),
        )
        started = time.monotonic()
        verdict = await asyncio.to_thread(active_gateway.submit_investigation, submission)
        timings["verification_latency_ms"] = round((time.monotonic() - started) * 1000)
        _trace(state, "submitted_to_trustguard", is_false_alarm=triage.is_false_alarm)
        _trace(state, "verdict_received", status=verdict.status, confidence=verdict.confidence)
        trace = state["trace"]
        result = {
            "run_id": run_id,
            "idempotency_key": signal.idempotency_key,
            "verdict": verdict.status,
            "is_false_alarm": triage.is_false_alarm,
            "domains": [domain.value for domain in triage.flagged_domains],
            "claims": [claim.model_dump(mode="json") for claim in state.get("claims", [])],
            "specialist_findings": [finding.model_dump(mode="json") for finding in findings],
            "causal_relationships": [
                relationship.model_dump(mode="json")
                for relationship in submission.causal_relationships
            ],
            "secondary_fault": any(claim.is_secondary_fault for claim in state.get("claims", [])),
            "ruled_out": [item.model_dump(mode="json") for item in state.get("ruled_out", [])],
            "missing_evidence_hints": [
                item.model_dump(mode="json") for item in state.get("missing", [])
            ],
            "regulatory_notices": state.get("regulatory", []),
            "unrecorded_changes": state.get("unrecorded", []),
            "verified_edges": verdict.verified_edges,
            "rejected_edges": verdict.rejected_edges,
            "confidence": verdict.confidence,
            "signature_valid": verdict.signature_valid,
            "report_sha256": verdict.report_sha256,
            "report_bundle": verdict.report_bundle,
            "usage_manifest": usage.model_dump(mode="json"),
            "reasoning_trace": trace,
            "dag_sanity_ok": state.get("dag_sanity_ok", True),
            "summary": sanitize_untrusted_text(signal.symptom).sanitized_text or "Incident investigation",
        }
        return {"result": result, "trace": trace, "timings": timings}

    graph.add_node("normalize_signal", normalize_node)
    graph.add_node("deterministic_triage", triage_node)
    graph.add_node("hypothesis_planner", planner_node)
    graph.add_node("specialist_fanout", specialist_fanout_node)
    graph.add_node("multi_fault_check", multi_fault_node)
    graph.add_node("local_dag_sanity_check", dag_node)
    graph.add_node("submit_to_trustguard", submit_node)
    graph.add_edge(START, "normalize_signal")
    graph.add_edge("normalize_signal", "deterministic_triage")
    graph.add_conditional_edges(
        "deterministic_triage",
        route_after_triage,
        {
            "short_circuit": "multi_fault_check",
            "plan_specialists": "hypothesis_planner",
        },
    )
    graph.add_conditional_edges(
        "hypothesis_planner",
        route_after_planning,
        {
            "fanout": "specialist_fanout",
            "join": "multi_fault_check",
        },
    )
    graph.add_edge("specialist_fanout", "multi_fault_check")
    graph.add_edge("multi_fault_check", "local_dag_sanity_check")
    graph.add_edge("local_dag_sanity_check", "submit_to_trustguard")
    graph.add_edge("submit_to_trustguard", END)
    return graph.compile()


async def run_investigation_async(
    raw_signal: dict[str, Any] | str,
    gateway: GatewayClient | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    active_gateway = gateway or MockGatewayClient()
    adapter = LLMAdapter(mode=mode)
    graph = build_coordinator_graph(active_gateway, adapter.mode, llm=adapter)
    final_state = await graph.ainvoke({
        "raw_signal": raw_signal,
        "trace": [],
        "timings": {},
        "started_at_monotonic": time.monotonic(),
    })
    return final_state["result"]


def run_investigation(
    raw_signal: dict[str, Any] | str,
    gateway: GatewayClient | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(run_investigation_async(raw_signal, gateway, mode))
    raise RuntimeError("Use run_investigation_async() when already inside an event loop.")
