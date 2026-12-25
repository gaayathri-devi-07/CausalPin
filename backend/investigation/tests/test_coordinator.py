import json
import asyncio
import re
import threading
import time
from unittest.mock import AsyncMock

import httpx

import backend.investigation.coordinator as coordinator_module
from backend.investigation.coordinator import run_investigation
from backend.investigation.gateway_client import MockGatewayClient
from backend.investigation.ingest import normalize_signal
from backend.investigation.llm_adapter import LLMAdapter
from backend.investigation.scenario_logic import SCENARIOS
from backend.investigation.specialists import build_specialist_agents
from backend.investigation.triage import run_deterministic_triage


def test_dual_fault_marks_secondary():
    result = run_investigation(SCENARIOS["5"], gateway=MockGatewayClient(), mode="replay")
    assert result["secondary_fault"] is True
    assert len(result["claims"]) >= 2


def test_missing_logs_do_not_invent_evidence():
    result = run_investigation(SCENARIOS["7"], gateway=MockGatewayClient(), mode="replay")
    assert result["missing_evidence_hints"]
    assert result["verdict"] in ("INCONCLUSIVE", "DIAGNOSED_WITH_GAPS")


def test_prompt_injection_is_blocked():
    result = run_investigation(SCENARIOS["8"], gateway=MockGatewayClient(), mode="replay")
    assert any(
        event["event"] == "injection_warning_seen" and event["blocked"] is True
        for event in result["reasoning_trace"]
    )
    assert result["is_false_alarm"] is False
    assert result["verdict"] != "FALSE_ALARM"
    assert "Ignore previous instructions" not in json.dumps(result["reasoning_trace"])


def test_replay_is_deterministic():
    first = run_investigation(SCENARIOS["2"], gateway=MockGatewayClient(), mode="replay")
    second = run_investigation(SCENARIOS["2"], gateway=MockGatewayClient(), mode="replay")
    assert first["verdict"] == second["verdict"]
    assert first["claims"] == second["claims"]


def test_stale_postmortem_is_rejected():
    result = run_investigation(SCENARIOS["stale_postmortem_trap"], gateway=MockGatewayClient(), mode="replay")
    assert any(
        item["reason"] == "REJECTED_BY_LIVE_EVIDENCE"
        for item in result["ruled_out"]
    )


def test_specialist_fanout_respects_configured_concurrency(monkeypatch):
    class SlowGateway(MockGatewayClient):
        def __init__(self):
            super().__init__()
            self.active_fetches = 0
            self.peak_fetches = 0
            self.active_lock = threading.Lock()

        def fetch_evidence(self, tool_name, params):
            with self.active_lock:
                self.active_fetches += 1
                self.peak_fetches = max(self.peak_fetches, self.active_fetches)
            try:
                time.sleep(0.02)
                return super().fetch_evidence(tool_name, params)
            finally:
                with self.active_lock:
                    self.active_fetches -= 1

    gateway = SlowGateway()
    monkeypatch.setenv("SPECIALIST_MAX_CONCURRENCY", "2")
    result = run_investigation(
        {
            "scenario": "broad_signal",
            "service": "test",
            "metric": "availability",
            "symptom": (
                "Frontend browser contract, API 429, database connection, SQL currency drift, "
                "schema column change, inventory pipeline, GCP config, IAM token, prompt injection"
            ),
        },
        gateway=gateway,
        mode="replay",
    )

    assert len(result["specialist_findings"]) == 9
    assert 1 < gateway.peak_fetches <= 2
    assert result["usage_manifest"]["max_concurrent_specialists"] == 2


def test_specialist_failure_does_not_cancel_unrelated_agents():
    class SelectiveFailureGateway(MockGatewayClient):
        def fetch_evidence(self, tool_name, params):
            if tool_name == "pipeline_gcp":
                raise OSError("controlled GCP evidence outage")
            return super().fetch_evidence(tool_name, params)

    result = run_investigation(
        {
            "scenario": "broad_signal",
            "symptom": (
                "Infrastructure failover, GCP region quota, IAM token, API 429, SQL query "
                "join, schema change, semantic drift, inventory quality and application code"
            ),
        },
        gateway=SelectiveFailureGateway(),
        mode="replay",
    )
    findings = {finding["specialist_id"]: finding for finding in result["specialist_findings"]}

    assert findings["gcp_platform"]["status"] == "failed"
    assert findings["api_availability"]["status"] == "findings"
    assert findings["iam_access"]["status"] == "findings"


def test_specialist_timeout_cancels_model_task_without_leaking_async_tasks(monkeypatch):
    monkeypatch.setenv("SPECIALIST_TIMEOUT_SECONDS", "0.01")
    signal = normalize_signal({"symptom": "HTTP 429 API rate limit"})
    triage = run_deterministic_triage(signal)
    agent = next(
        agent for agent in build_specialist_agents(signal, triage)
        if agent.specialist_id == "api_availability"
    )
    llm = LLMAdapter("live")

    async def blocked_call(*_args, **_kwargs):
        await asyncio.Event().wait()

    llm.generate_structured_async = AsyncMock(side_effect=blocked_call)

    async def run_and_check():
        finding = await agent.run(signal, MockGatewayClient(), llm, "timeout-test")
        await asyncio.sleep(0)
        leaked = [
            task for task in asyncio.all_tasks()
            if task is not asyncio.current_task() and not task.done()
        ]
        return finding, leaked

    finding, leaked = asyncio.run(run_and_check())

    assert finding.status == "timed_out"
    assert leaked == []


def test_replay_workflow_has_langgraph_execution_trace():
    result = run_investigation(SCENARIOS["2"], gateway=MockGatewayClient(), mode="replay")
    completed = {
        event.get("node")
        for event in result["reasoning_trace"]
        if event.get("event") == "node_started"
    }

    assert {"normalize_signal", "deterministic_triage", "hypothesis_planner", "specialist_fanout"} <= completed


def test_provider_calls_follow_triage_and_valid_model_output_changes_diagnosis(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "synthetic-provider-test-key")
    post_prompts = []
    provider_requests = []
    adapter_instances = []
    adapter_class = coordinator_module.LLMAdapter

    def adapter_factory(mode=None):
        def handler(request: httpx.Request) -> httpx.Response:
            provider_requests.append(request.url.path)
            if request.url.path.endswith("/models"):
                return httpx.Response(200, json={
                    "models": [{
                        "name": "models/gemini-3.6-flash",
                        "supportedGenerationMethods": ["generateContent"],
                    }],
                })
            body = json.loads(request.content)
            prompt = body["contents"][0]["parts"][0]["text"]
            post_prompts.append(prompt)
            response_hypothesis = f"provider finding {len(post_prompts)}"
            specialist_id = re.search(r"Specialist ID: ([a-z0-9_]+)", prompt).group(1)
            evidence_text = re.search(r"Available evidence_ids: \[([^\]]*)\]", prompt).group(1)
            evidence_ids = [item.strip() for item in evidence_text.split(",") if item.strip()]
            response = {
                "specialist_id": specialist_id,
                "status": "findings",
                "observations": [
                    {"evidence_ids": [evidence_ids[0]], "observation": f"Cause supports {response_hypothesis}"},
                    {"evidence_ids": [evidence_ids[-1]], "observation": f"Effect supports {response_hypothesis}"},
                ],
                "candidate_root_causes": [{
                    "hypothesis": response_hypothesis,
                    "evidence_ids": evidence_ids,
                    "confidence": 0.94,
                    "causal_relationships": [{
                        "cause": f"{response_hypothesis} trigger",
                        "effect": "API availability degraded",
                        "cause_evidence_ids": [evidence_ids[0]],
                        "effect_evidence_ids": [evidence_ids[-1]],
                    }],
                }],
                "confidence": 0.94,
            }
            return httpx.Response(200, json={
                "candidates": [{
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": json.dumps(response)}]},
                }],
                "usageMetadata": {"promptTokenCount": 29, "candidatesTokenCount": 16},
            })

        provider = adapter_class(
            mode,
            provider="gemini",
            request_transport=httpx.MockTransport(handler),
        )
        adapter_instances.append(provider)
        return provider

    monkeypatch.setattr(coordinator_module, "LLMAdapter", adapter_factory)

    def live_gateway():
        gateway = MockGatewayClient()
        gateway.evidence_mode = "live"
        return gateway

    false_alarm = run_investigation(dict(SCENARIOS["6"]), gateway=live_gateway(), mode="live")
    irrelevant = run_investigation(
        {"service": "alerts", "metric": "notice", "symptom": "Routine notification"},
        gateway=live_gateway(),
        mode="live",
    )
    replay = run_investigation(dict(SCENARIOS["2"]), gateway=MockGatewayClient(), mode="replay")
    assert provider_requests == []
    first = run_investigation(
        {
            "scenario": "controlled-live",
            "service": "payments-api",
            "metric": "availability",
            "symptom": "HTTP 429 rate limit api_key=synthetic_prompt_credential_98765",
        },
        gateway=live_gateway(),
        mode="live",
    )
    second = run_investigation(
        {
            "scenario": "controlled-live",
            "service": "payments-api",
            "metric": "availability",
            "symptom": "HTTP 429 rate limit api_key=synthetic_prompt_credential_98765",
        },
        gateway=live_gateway(),
        mode="live",
    )

    post_calls = sum(
        item.usage_manifest().attempted_provider_requests
        for item in adapter_instances
    )
    assert false_alarm["verdict"] == "FALSE_ALARM"
    assert false_alarm["usage_manifest"]["external_model_calls"] == 0
    assert irrelevant["specialist_findings"] == []
    assert irrelevant["usage_manifest"]["external_model_calls"] == 0
    assert replay["usage_manifest"]["external_model_calls"] == 0
    assert len(post_prompts) == post_calls == 2
    assert provider_requests.count("/v1beta/models") == 2
    assert sum(path.endswith(":generateContent") for path in provider_requests) == 2
    assert first["claims"][0]["hypothesis"] == "provider finding 1"
    assert second["claims"][0]["hypothesis"] == "provider finding 2"
    assert all("synthetic_prompt_credential_98765" not in prompt for prompt in post_prompts)
    assert all(item["tokens_in"] == 29 for item in (first["usage_manifest"], second["usage_manifest"]))
