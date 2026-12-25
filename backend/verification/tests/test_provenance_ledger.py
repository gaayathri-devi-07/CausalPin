
import json
from datetime import datetime, timezone

import pytest

from backend.verification.app.evidence.models import EvidenceRecord
from backend.verification.app.evidence.provenance import EvidenceProvenance
from backend.verification.app.evidence.hashing import calculate_sha256
from backend.verification.app.evidence.ledger import EvidenceLedger


def create_evidence():
    content = "Database connection timeout detected."

    return EvidenceRecord(
        incident_id="INC-001",
        source_type="application_log",
        source_reference="app.log",
        event_time=datetime.now(timezone.utc),
        content=content,
        content_hash=calculate_sha256(content),
    )


def create_provenance(evidence):
    return EvidenceProvenance(
        evidence_id=evidence.evidence_id,
        source_type=evidence.source_type,
        source_reference=evidence.source_reference,
        collection_method="direct_collection",
        collector_identity="causalpin-member2",
        source_timestamp=evidence.event_time,
        source_metadata={"environment": "test"},
    )


def test_adds_and_retrieves_provenance(tmp_path):
    ledger = EvidenceLedger(
        storage_path=str(tmp_path / "evidence.jsonl"),
        provenance_path=str(tmp_path / "provenance.jsonl"),
    )

    evidence = create_evidence()
    provenance = create_provenance(evidence)

    ledger.add_evidence(evidence)
    ledger.add_provenance(provenance)

    retrieved = ledger.get_provenance(evidence.evidence_id)

    assert retrieved is not None
    assert retrieved.evidence_id == evidence.evidence_id
    assert retrieved.collection_method == "direct_collection"


def test_provenance_survives_ledger_recreation(tmp_path):
    evidence_path = tmp_path / "evidence.jsonl"
    provenance_path = tmp_path / "provenance.jsonl"

    ledger = EvidenceLedger(
        storage_path=str(evidence_path),
        provenance_path=str(provenance_path),
    )

    evidence = create_evidence()
    provenance = create_provenance(evidence)

    ledger.add_evidence(evidence)
    ledger.add_provenance(provenance)

    new_ledger = EvidenceLedger(
        storage_path=str(evidence_path),
        provenance_path=str(provenance_path),
    )

    retrieved = new_ledger.get_provenance(evidence.evidence_id)

    assert retrieved is not None
    assert retrieved.evidence_id == evidence.evidence_id


def test_rejects_provenance_for_unknown_evidence(tmp_path):
    ledger = EvidenceLedger(
        storage_path=str(tmp_path / "evidence.jsonl"),
        provenance_path=str(tmp_path / "provenance.jsonl"),
    )

    evidence = create_evidence()
    provenance = create_provenance(evidence)

    with pytest.raises(ValueError, match="unknown evidence"):
        ledger.add_provenance(provenance)


def test_rejects_duplicate_provenance(tmp_path):
    ledger = EvidenceLedger(
        storage_path=str(tmp_path / "evidence.jsonl"),
        provenance_path=str(tmp_path / "provenance.jsonl"),
    )

    evidence = create_evidence()
    provenance = create_provenance(evidence)

    ledger.add_evidence(evidence)
    ledger.add_provenance(provenance)

    with pytest.raises(ValueError, match="already exists"):
        ledger.add_provenance(provenance)


def test_detects_modified_provenance(tmp_path):
    evidence_path = tmp_path / "evidence.jsonl"
    provenance_path = tmp_path / "provenance.jsonl"

    ledger = EvidenceLedger(
        storage_path=str(evidence_path),
        provenance_path=str(provenance_path),
    )

    evidence = create_evidence()
    provenance = create_provenance(evidence)

    ledger.add_evidence(evidence)
    ledger.add_provenance(provenance)

    entries = json.loads(provenance_path.read_text(encoding="utf-8"))
    entries["provenance"]["collector_identity"] = "modified-collector"

    provenance_path.write_text(
        json.dumps(entries) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="hash verification failed"):
        EvidenceLedger(
            storage_path=str(evidence_path),
            provenance_path=str(provenance_path),
        )


def test_detects_provenance_without_evidence(tmp_path):
    evidence_path = tmp_path / "evidence.jsonl"
    provenance_path = tmp_path / "provenance.jsonl"

    ledger = EvidenceLedger(
        storage_path=str(evidence_path),
        provenance_path=str(provenance_path),
    )

    evidence = create_evidence()
    provenance = create_provenance(evidence)

    ledger.add_evidence(evidence)
    ledger.add_provenance(provenance)

    # Simulate evidence disappearing while provenance remains.
    evidence_path.write_text("", encoding="utf-8")

    with pytest.raises(
        ValueError,
        match="Provenance references unknown evidence",
    ):
        EvidenceLedger(
            storage_path=str(evidence_path),
            provenance_path=str(provenance_path),
        )
