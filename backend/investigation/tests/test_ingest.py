from backend.investigation.ingest import normalize_signal


def test_ingest_normalizes_mixed_timezone_and_malformed_timestamp():
    signal = normalize_signal({
        "service": "api",
        "metric": "latency",
        "symptom": "slow",
        "timestamp": "2026-01-01T10:00:00+05:30",
        "unknown_field": True,
    })
    assert signal.timestamp_utc.isoformat() == "2026-01-01T04:30:00+00:00"
    assert signal.idempotency_key


def test_ingest_handles_unknown_string_and_missing_timestamp():
    signal = normalize_signal("not-json")
    assert signal.clock_gap is True
    assert signal.raw_payload == "not-json"
