
import json
from datetime import datetime, timezone

import pytest

from backend.verification.app.evidence.collector import EvidenceCollector
from backend.verification.app.evidence.ledger import EvidenceLedger, GENESIS_HASH


def create_test_evidence(content="Database connection failed"):
    collector = EvidenceCollector()

    return collector.collect(
        incident_id="INC-LEDGER-001",
        source_type="application_log",
        source_reference="app-server-01",
        event_time=datetime.now(timezone.utc),
        content=content,
    )


def test_adds_evidence_to_ledger(tmp_path):
    ledger = EvidenceLedger(str(tmp_path / "ledger.jsonl"))
    evidence = create_test_evidence()

    ledger.add_evidence(evidence)

    records = ledger.get_all_evidence()

    assert len(records) == 1
    assert records[0].evidence_id == evidence.evidence_id


def test_retrieves_multiple_evidence_records(tmp_path):
    ledger = EvidenceLedger(str(tmp_path / "ledger.jsonl"))

    first = create_test_evidence("Database timeout")
    second = create_test_evidence("API request failed")

    ledger.add_evidence(first)
    ledger.add_evidence(second)

    records = ledger.get_all_evidence()

    assert len(records) == 2


def test_rejects_duplicate_evidence_id(tmp_path):
    ledger = EvidenceLedger(str(tmp_path / "ledger.jsonl"))
    evidence = create_test_evidence()

    ledger.add_evidence(evidence)

    with pytest.raises(ValueError, match="already exists"):
        ledger.add_evidence(evidence)


def test_rejects_invalid_content_hash(tmp_path):
    ledger = EvidenceLedger(str(tmp_path / "ledger.jsonl"))
    evidence = create_test_evidence()

    evidence.content_hash = "0" * 64

    with pytest.raises(ValueError, match="content hash"):
        ledger.add_evidence(evidence)


def test_detects_modified_evidence_content(tmp_path):
    path = tmp_path / "ledger.jsonl"
    ledger = EvidenceLedger(str(path))

    ledger.add_evidence(create_test_evidence())

    entry = json.loads(path.read_text(encoding="utf-8"))
    entry["evidence"]["content"] = "Database connection recovered"

    path.write_text(
        json.dumps(entry) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="content integrity"):
        ledger.get_all_evidence()


def test_detects_modified_entry_hash(tmp_path):
    path = tmp_path / "ledger.jsonl"
    ledger = EvidenceLedger(str(path))

    ledger.add_evidence(create_test_evidence())

    entry = json.loads(path.read_text(encoding="utf-8"))
    entry["entry_hash"] = "0" * 64

    path.write_text(
        json.dumps(entry) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Entry hash verification"):
        ledger.get_all_evidence()


def test_empty_ledger_returns_empty_list(tmp_path):
    ledger = EvidenceLedger(str(tmp_path / "empty.jsonl"))

    assert ledger.get_all_evidence() == []


def test_preserves_evidence_order(tmp_path):
    ledger = EvidenceLedger(str(tmp_path / "ledger.jsonl"))

    first = create_test_evidence("First event")
    second = create_test_evidence("Second event")

    ledger.add_evidence(first)
    ledger.add_evidence(second)

    records = ledger.get_all_evidence()

    assert records[0].evidence_id == first.evidence_id
    assert records[1].evidence_id == second.evidence_id


def test_first_entry_uses_genesis_hash(tmp_path):
    path = tmp_path / "ledger.jsonl"
    ledger = EvidenceLedger(str(path))

    ledger.add_evidence(create_test_evidence())

    entry = json.loads(path.read_text(encoding="utf-8"))

    assert entry["previous_hash"] == GENESIS_HASH


def test_detects_modified_previous_link(tmp_path):
    path = tmp_path / "ledger.jsonl"
    ledger = EvidenceLedger(str(path))

    ledger.add_evidence(create_test_evidence("First event"))
    ledger.add_evidence(create_test_evidence("Second event"))

    entries = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
    ]

    entries[1]["previous_hash"] = "0" * 64

    path.write_text(
        "\n".join(json.dumps(entry) for entry in entries) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Hash-chain link"):
        ledger.get_all_evidence()
