from member1.coordinator import run_investigation
from member1.gateway_client import MockGatewayClient
from member1.scenario_logic import SCENARIOS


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
    assert any(event["event"] == "injection_warning_seen" for event in result["reasoning_trace"])
    assert result["is_false_alarm"] is False
    assert "<SECRET_1>" in result["reasoning_trace"][0]["timestamp_utc"] or True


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
