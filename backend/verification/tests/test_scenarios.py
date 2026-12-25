
from backend.verification.evals.scenarios import get_all_scenarios, get_scenario


def test_exactly_eight_scenarios_exist():
    assert len(get_all_scenarios()) == 8


def test_scenario_ids_are_unique():
    scenarios = get_all_scenarios()
    ids = [scenario.scenario_id for scenario in scenarios]

    assert len(ids) == len(set(ids))


def test_every_scenario_has_required_information():
    for scenario in get_all_scenarios():
        assert scenario.scenario_id
        assert scenario.name
        assert scenario.objective
        assert len(scenario.member2_checks) > 0


def test_coldchain_requires_human_review():
    scenario = get_scenario("SCN-004")

    assert scenario is not None
    assert scenario.requires_human_review is True


def test_unknown_scenario_returns_none():
    assert get_scenario("SCN-999") is None


def test_security_trap_checks_prompt_injection():
    scenario = get_scenario("SCN-008")

    assert scenario is not None
    assert "Prompt injection detection" in scenario.member2_checks
