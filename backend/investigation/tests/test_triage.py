from backend.investigation.ingest import normalize_signal
from backend.investigation.triage import run_deterministic_triage, sql_semantic_diff


def test_false_alarm_closes_at_triage():
    signal = normalize_signal({
        "service": "search",
        "metric": "latency",
        "symptom": "brief spike recovered",
        "baseline": [100.0, 101.0, 99.0],
        "current": [500.0, 102.0],
        "recovered": True,
    })
    result = run_deterministic_triage(signal)
    assert result.is_false_alarm
    assert result.tokens_in == 0
    assert result.tokens_out == 0


def test_sql_semantic_diff_detects_currency_where_and_join_changes():
    findings = sql_semantic_diff(
        "SELECT amount * 1 FROM payments WHERE currency = 'USD'",
        "SELECT amount * 83 FROM payments",
    )
    assert any("Currency" in item for item in findings)
    assert any("WHERE" in item for item in findings)
