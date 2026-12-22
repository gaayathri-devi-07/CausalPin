from member1.gateway_client import MockGatewayClient
from member1.ingest import normalize_signal
from member1.llm_adapter import LLMAdapter
from member1.specialists import BackendSpecialist
from member1.prompts import build_specialist_prompt, wrap_untrusted
from member1.scenario_logic import SCENARIOS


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
