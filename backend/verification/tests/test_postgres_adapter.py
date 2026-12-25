
import pytest

from backend.verification.app.adapters import postgres_adapter
from backend.verification.app.evidence.collector import EvidenceCollector
from backend.verification.app.evidence.ledger import EvidenceLedger


@pytest.fixture
def collector():
    return EvidenceCollector()


@pytest.fixture
def ledger(tmp_path):
    return EvidenceLedger(
        storage_path=str(tmp_path / "evidence.jsonl"),
        provenance_path=str(tmp_path / "provenance.jsonl"),
    )


@pytest.fixture
def sample_database_row():
    return {
        "log_id": 101,
        "incident_id": "INC-001",
        "source_type": "application_log",
        "source_reference": "server-log-101",
        "event_time": "2026-12-23T09:00:00Z",
        "content": "Database connection pool exhausted.",
        "severity": "ERROR",
    }


def test_collects_database_logs_successfully(
    monkeypatch, collector, ledger, sample_database_row
):
    monkeypatch.setattr(
        postgres_adapter,
        "execute_readonly_query",
        lambda query, params: [sample_database_row],
    )

    result = postgres_adapter.collect_incident_logs(
        "INC-001", collector, ledger
    )

    assert result["incident_id"] == "INC-001"
    assert result["database_logs_found"] == 1
    assert result["evidence_collected"] == 1
    assert result["duplicates_skipped"] == 0
    assert len(ledger.get_all_evidence()) == 1
    assert len(ledger.get_all_provenance()) == 1


def test_prevents_duplicate_database_log_collection(
    monkeypatch, collector, ledger, sample_database_row
):
    monkeypatch.setattr(
        postgres_adapter,
        "execute_readonly_query",
        lambda query, params: [sample_database_row],
    )

    first_result = postgres_adapter.collect_incident_logs(
        "INC-001", collector, ledger
    )

    second_result = postgres_adapter.collect_incident_logs(
        "INC-001", collector, ledger
    )

    assert first_result["evidence_collected"] == 1
    assert second_result["evidence_collected"] == 0
    assert second_result["duplicates_skipped"] == 1
    assert len(ledger.get_all_evidence()) == 1
    assert len(ledger.get_all_provenance()) == 1


def test_handles_empty_database_results(
    monkeypatch, collector, ledger
):
    monkeypatch.setattr(
        postgres_adapter,
        "execute_readonly_query",
        lambda query, params: [],
    )

    result = postgres_adapter.collect_incident_logs(
        "INC-001", collector, ledger
    )

    assert result["database_logs_found"] == 0
    assert result["evidence_collected"] == 0
    assert result["duplicates_skipped"] == 0


def test_propagates_database_errors(
    monkeypatch, collector, ledger
):
    def raise_database_error(query, params):
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(
        postgres_adapter,
        "execute_readonly_query",
        raise_database_error,
    )

    with pytest.raises(RuntimeError, match="Database unavailable"):
        postgres_adapter.collect_incident_logs(
            "INC-001", collector, ledger
        )


def test_rejects_empty_incident_id(collector, ledger):
    with pytest.raises(
        ValueError, match="incident_id cannot be empty"
    ):
        postgres_adapter.collect_incident_logs(
            "", collector, ledger
        )


def test_rolls_back_evidence_when_provenance_storage_fails(
    monkeypatch, collector, ledger, sample_database_row
):
    monkeypatch.setattr(
        postgres_adapter,
        "execute_readonly_query",
        lambda query, params: [sample_database_row],
    )

    original_evidence = (
        ledger.storage_path.read_bytes()
        if ledger.storage_path.exists()
        else b""
    )

    original_provenance = (
        ledger.provenance_path.read_bytes()
        if ledger.provenance_path.exists()
        else b""
    )

    def fail_provenance(provenance):
        raise OSError("Simulated provenance storage failure")

    monkeypatch.setattr(
        ledger,
        "add_provenance",
        fail_provenance,
    )

    with pytest.raises(
        OSError, match="Simulated provenance storage failure"
    ):
        postgres_adapter.collect_incident_logs(
            "INC-001", collector, ledger
        )

    current_evidence = (
        ledger.storage_path.read_bytes()
        if ledger.storage_path.exists()
        else b""
    )

    current_provenance = (
        ledger.provenance_path.read_bytes()
        if ledger.provenance_path.exists()
        else b""
    )

    assert current_evidence == original_evidence
    assert current_provenance == original_provenance
    assert ledger.get_all_evidence() == []
    assert ledger.get_all_provenance() == []
