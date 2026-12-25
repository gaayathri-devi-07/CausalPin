import asyncio
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import httpx

from backend.investigation.contracts import (
    CandidateRootCause,
    EvidenceResponse,
    ProposedCausalRelationship,
    SpecialistResponse,
)
from backend.investigation.gateway_client import MockGatewayClient
from backend.investigation.ingest import normalize_signal
from backend.investigation.llm_adapter import LLMAdapter, LLMResult
from backend.investigation.specialists import BackendSpecialist, build_specialist_agents
from backend.investigation.prompts import build_specialist_prompt, wrap_untrusted
from backend.investigation.scenario_logic import SCENARIOS
from backend.investigation.triage import run_deterministic_triage


def test_specialist_prompt_preserves_redaction_tags_and_wraps_evidence():
    gateway = MockGatewayClient()
    evidence = gateway.fetch_evidence("iam_auth", {"scenario": "prompt_injection"})
    evidence.redacted_content += " <USER_1> <SECRET_1>"
    prompt = build_specialist_prompt("security", "expired IAM", [evidence])
    assert "<USER_1>" in prompt
    assert "<SECRET_1>" in prompt
    assert "<untrusted_data" in wrap_untrusted(evidence)
    assert "passive evidence" in prompt


def test_backend_specialist_returns_typed_result():
    result = BackendSpecialist(MockGatewayClient(), LLMAdapter("replay")).run(
        normalize_signal({"symptom": "HTTP 429", "metric": "latency", "service": "api"})
    )
    assert result.domain.value == "backend"


def test_scenario_one_through_four_have_distinct_fixture_evidence_ids():
    gateway = MockGatewayClient()
    evidence_ids = [
        gateway.fetch_evidence(
            "sql_semantics",
            {"scenario": SCENARIOS[str(index)]["scenario"]},
        ).evidence_id
        for index in range(1, 5)
    ]
    assert len(set(evidence_ids)) == 4


def test_nine_named_specialists_activate_independently_for_matching_signals():
    signal = normalize_signal({
        "scenario": "broad_signal",
        "symptom": (
            "Frontend browser contract, API 429, database connection, SQL currency drift, "
            "schema column change, inventory pipeline, GCP config, IAM token, prompt injection"
        ),
    })
    triage = run_deterministic_triage(signal)

    agents = build_specialist_agents(signal, triage)

    assert {agent.specialist_id for agent in agents} == {
        "infrastructure",
        "iam_access",
        "gcp_platform",
        "api_availability",
        "sql_query",
        "schema_contract",
        "semantic_drift",
        "data_quality",
        "application_code",
    }
    assert len({agent.name for agent in agents}) == 9
    assert len({agent.strategy for agent in agents}) == 9


def test_infrastructure_and_gcp_specialists_are_separately_activated():
    signal = normalize_signal({
        "symptom": "Database failover occurred after a GCP region quota warning",
    })
    triage = run_deterministic_triage(signal)

    agents = build_specialist_agents(signal, triage)

    assert {agent.specialist_id for agent in agents} >= {"infrastructure", "gcp_platform"}
    assert next(agent for agent in agents if agent.specialist_id == "infrastructure").evidence_tool == "database_connection"
    assert next(agent for agent in agents if agent.specialist_id == "gcp_platform").evidence_tool == "pipeline_gcp"


def test_sql_and_semantic_drift_specialists_are_separately_activated():
    signal = normalize_signal({
        "symptom": "Currency metric semantic drift",
        "sql_before": "SELECT amount * 1 FROM payments",
        "sql_after": "SELECT amount * 83 FROM payments",
    })
    triage = run_deterministic_triage(signal)

    agents = build_specialist_agents(signal, triage)

    assert {agent.specialist_id for agent in agents} >= {"sql_query", "semantic_drift"}


def test_provider_cannot_create_claims_with_uncollected_evidence(monkeypatch):
    signal = normalize_signal({
        "scenario": "semantic_drift",
        "symptom": "Currency semantic drift with healthy row counts",
    })
    triage = run_deterministic_triage(signal)
    agent = next(
        agent for agent in build_specialist_agents(signal, triage)
        if agent.specialist_id == "semantic_drift"
    )
    llm = LLMAdapter("live", provider="gemini")
    response = SpecialistResponse(
        specialist_id="semantic_drift",
        status="findings",
        candidate_root_causes=[CandidateRootCause(
            hypothesis="invented cause",
            evidence_ids=["not-collected"],
            confidence=0.9,
            causal_relationships=[ProposedCausalRelationship(
                cause="invented cause",
                effect="invented effect",
                cause_evidence_ids=["not-collected"],
                effect_evidence_ids=["not-collected"],
            )],
        )],
    )
    monkeypatch.setattr(
        llm,
        "generate_structured_async",
        AsyncMock(return_value=(
            response,
            LLMResult(output=response, model_calls=1, token_estimate=0),
        )),
    )

    finding = asyncio.run(agent.run(
        signal,
        MockGatewayClient(),
        llm,
        "test-run",
    ))

    assert finding.status == "failed"
    assert finding.model_output_rejected is True
    assert finding.candidate_root_causes == []
    assert finding.missing_evidence


def test_evidence_reference_rejection_preserves_real_provider_usage(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "synthetic-provider-test-key")
    signal = normalize_signal({"symptom": "Currency semantic drift"})
    triage = run_deterministic_triage(signal)
    agent = next(
        agent for agent in build_specialist_agents(signal, triage)
        if agent.specialist_id == "semantic_drift"
    )
    response = {
        "specialist_id": "semantic_drift",
        "status": "findings",
        "candidate_root_causes": [{
            "hypothesis": "fabricated cause",
            "evidence_ids": ["fabricated-evidence"],
            "confidence": 1.0,
            "causal_relationships": [{
                "cause": "fabricated cause",
                "effect": "fabricated effect",
                "cause_evidence_ids": ["fabricated-evidence"],
                "effect_evidence_ids": ["fabricated-evidence"],
            }],
        }],
        "confidence": 1.0,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={
                "models": [{
                    "name": "models/gemini-3.6-flash",
                    "supportedGenerationMethods": ["generateContent"],
                }],
            })
        return httpx.Response(200, json={
            "candidates": [{
                "finishReason": "STOP",
                "content": {"parts": [{"text": json.dumps(response)}]},
            }],
            "usageMetadata": {"promptTokenCount": 13, "candidatesTokenCount": 7},
        })

    llm = LLMAdapter(
        "live",
        model="gemini-3.6-flash",
        request_transport=httpx.MockTransport(handler),
    )
    finding = asyncio.run(agent.run(signal, MockGatewayClient(), llm, "rejected-claim-test"))
    usage = llm.usage_manifest()

    assert finding.status == "failed"
    assert finding.model_output_rejected is True
    assert finding.candidate_root_causes == []
    assert usage.attempted_provider_requests == 1
    assert usage.successful_model_requests == 1
    assert usage.failed_model_requests == 0
    assert usage.tokens_in == 13
    assert usage.tokens_out == 7


def test_distinct_valid_model_responses_change_specialist_findings():
    signal = normalize_signal({
        "scenario": "semantic_drift",
        "symptom": "Currency semantic drift",
    })
    triage = run_deterministic_triage(signal)
    agent = next(
        agent for agent in build_specialist_agents(signal, triage)
        if agent.specialist_id == "semantic_drift"
    )

    class EvidenceGateway:
        def __init__(self):
            self.index = 0

        def fetch_evidence(self, _tool_name, params):
            self.index += 1
            event_time = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=self.index)
            return EvidenceResponse(
                evidence_id=f"source-{params['phase']}",
                source_ref=f"source:{params['phase']}",
                timestamp_utc=event_time,
                collected_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
                timestamp_source="database_event_time",
                redacted_content=f"Trusted record {params['phase']}",
                status="OK",
            )

    async def finding_for(hypothesis: str):
        response = SpecialistResponse(
            specialist_id="semantic_drift",
            status="findings",
            observations=[
                {"evidence_ids": ["source-cause"], "observation": f"Cause evidence for {hypothesis}"},
                {"evidence_ids": ["source-effect"], "observation": f"Effect evidence for {hypothesis}"},
            ],
            candidate_root_causes=[CandidateRootCause(
                hypothesis=hypothesis,
                evidence_ids=["source-cause", "source-effect"],
                confidence=0.8,
                causal_relationships=[ProposedCausalRelationship(
                    cause=hypothesis,
                    effect="payment total changed",
                    cause_evidence_ids=["source-cause"],
                    effect_evidence_ids=["source-effect"],
                )],
            )],
            confidence=0.8,
        )
        llm = LLMAdapter("live")
        llm.generate_structured_async = AsyncMock(return_value=(
            response,
            LLMResult(output=response, model_calls=1, token_estimate=30),
        ))
        return await agent.run(signal, EvidenceGateway(), llm, "controlled-live-run")

    first = asyncio.run(finding_for("USD-to-INR conversion changed the payment unit"))
    second = asyncio.run(finding_for("Rounding rule changed the payment total"))

    assert first.status == second.status == "findings"
    assert first.candidate_root_causes[0].hypothesis != second.candidate_root_causes[0].hypothesis
    assert first.observations[0].observation != second.observations[0].observation
    assert first.causal_relationships and second.causal_relationships


def test_temporal_validation_rejects_contradictory_evidence_ranges():
    signal = normalize_signal({"symptom": "SQL currency semantic drift"})
    triage = run_deterministic_triage(signal)
    agent = next(
        agent for agent in build_specialist_agents(signal, triage)
        if agent.specialist_id == "semantic_drift"
    )
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    evidence = [
        EvidenceResponse(
            evidence_id=evidence_id,
            source_ref=evidence_id,
            timestamp_utc=base + timedelta(hours=offset),
            collected_at=base + timedelta(days=1),
            timestamp_source="database_event_time",
            redacted_content=evidence_id,
            status="OK",
        )
        for evidence_id, offset in (("cause-early", 1), ("cause-late", 3), ("effect-early", 2), ("effect-late", 4))
    ]

    relationship = agent._validate_temporal_relationship(
        ProposedCausalRelationship(
            cause="cause",
            effect="effect",
            cause_evidence_ids=["cause-early", "cause-late"],
            effect_evidence_ids=["effect-early", "effect-late"],
        ),
        evidence,
        "conflicting event ordering",
    )

    assert relationship is None


def test_temporal_validation_rejects_unknown_timestamps_and_normalizes_utc():
    signal = normalize_signal({"symptom": "SQL currency semantic drift"})
    triage = run_deterministic_triage(signal)
    agent = next(
        agent for agent in build_specialist_agents(signal, triage)
        if agent.specialist_id == "semantic_drift"
    )
    cause_time = datetime.fromisoformat("2026-01-01T00:00:00+02:00")
    effect_time = datetime.fromisoformat("2026-01-01T00:00:01+02:00")
    collected = datetime.fromisoformat("2026-01-02T00:00:00+02:00")
    evidence = [
        EvidenceResponse(
            evidence_id=evidence_id,
            source_ref=evidence_id,
            timestamp_utc=event_time,
            collected_at=collected,
            timestamp_source="database_event_time",
            redacted_content=evidence_id,
            status="OK",
        )
        for evidence_id, event_time in (("cause", cause_time), ("effect", effect_time))
    ]
    proposal = ProposedCausalRelationship(
        cause="cause",
        effect="effect",
        cause_evidence_ids=["cause"],
        effect_evidence_ids=["effect"],
    )

    relationship = agent._validate_temporal_relationship(proposal, evidence, "valid ordering")
    insufficient = agent._validate_temporal_relationship(
        ProposedCausalRelationship(
            cause="same event claimed as cause",
            effect="same event claimed as effect",
            cause_evidence_ids=["cause"],
            effect_evidence_ids=["cause"],
        ),
        evidence,
        "insufficient ordering",
    )
    evidence[0].timestamp_source = "unknown"
    unknown_timestamp = agent._validate_temporal_relationship(proposal, evidence, "unknown ordering")

    assert relationship is not None
    assert relationship.cause_event_time.tzinfo == timezone.utc
    assert insufficient is None
    assert unknown_timestamp is None
