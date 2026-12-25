
import hashlib
import json
from pathlib import Path

from backend.verification.app.evidence.models import EvidenceRecord
from backend.verification.app.evidence.provenance import EvidenceProvenance
from backend.verification.app.evidence.hashing import verify_sha256


GENESIS_HASH = "0" * 64


class EvidenceLedger:
    """
    Stores evidence and provenance in separate JSONL files.

    Both files use hash chains to detect modifications.
    """

    def __init__(
        self,
        storage_path: str = "backend/verification/evidence_storage/ledger.jsonl",
        provenance_path: str | None = None,
    ):
        self.storage_path = Path(storage_path)

        if provenance_path is None:
            self.provenance_path = self.storage_path.with_name(
                f"{self.storage_path.stem}_provenance.jsonl"
            )
        else:
            self.provenance_path = Path(provenance_path)

        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.provenance_path.parent.mkdir(parents=True, exist_ok=True)

        self.get_all_evidence()
        self.get_all_provenance()

    @staticmethod
    def _canonical_json(payload: dict) -> str:
        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

    @classmethod
    def _calculate_entry_hash(
        cls,
        evidence: EvidenceRecord,
        previous_hash: str,
    ) -> str:
        payload = {
            "evidence": evidence.model_dump(mode="json"),
            "previous_hash": previous_hash,
        }

        return hashlib.sha256(
            cls._canonical_json(payload).encode("utf-8")
        ).hexdigest()

    @classmethod
    def _calculate_provenance_hash(
        cls,
        provenance: EvidenceProvenance,
        previous_hash: str,
    ) -> str:
        payload = {
            "provenance": provenance.model_dump(mode="json"),
            "previous_hash": previous_hash,
        }

        return hashlib.sha256(
            cls._canonical_json(payload).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _read_entries(path: Path) -> list[dict]:
        if not path.exists():
            return []

        entries = []

        with path.open("r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                if not line.strip():
                    raise ValueError(
                        f"Empty ledger entry at line {line_number}."
                    )

                try:
                    entry = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"Invalid JSON at ledger line {line_number}."
                    ) from error

                if not isinstance(entry, dict):
                    raise ValueError(
                        f"Invalid ledger entry at line {line_number}."
                    )

                entries.append(entry)

        return entries

    def add_evidence(self, evidence: EvidenceRecord) -> None:
        if not verify_sha256(evidence.content, evidence.content_hash):
            raise ValueError(
                "Evidence content hash verification failed."
            )

        existing_records = self.get_all_evidence()

        existing_ids = {
            record.evidence_id for record in existing_records
        }

        if evidence.evidence_id in existing_ids:
            raise ValueError("Evidence ID already exists.")

        entries = self._read_entries(self.storage_path)

        previous_hash = (
            entries[-1]["entry_hash"]
            if entries
            else GENESIS_HASH
        )

        entry_hash = self._calculate_entry_hash(
            evidence,
            previous_hash,
        )

        entry = {
            "evidence": evidence.model_dump(mode="json"),
            "previous_hash": previous_hash,
            "entry_hash": entry_hash,
        }

        with self.storage_path.open("a", encoding="utf-8") as file:
            file.write(self._canonical_json(entry) + "\n")

    def add_evidence_with_provenance(
        self,
        evidence: EvidenceRecord,
        provenance: EvidenceProvenance,
    ) -> None:
        """
        Store evidence and provenance together.

        If either write fails, restore both files to their
        original sizes to prevent incomplete records.
        """

        if evidence.evidence_id != provenance.evidence_id:
            raise ValueError(
                "Evidence and provenance IDs do not match."
            )

        paths = [
            self.storage_path,
            self.provenance_path,
        ]

        # Remember the original state of both files.
        snapshots = {
            path: (
                path.exists(),
                path.stat().st_size if path.exists() else 0,
            )
            for path in paths
        }

        try:
            self.add_evidence(evidence)
            self.add_provenance(provenance)

        except Exception:
            rollback_errors = []

            # Restore both files to their original state.
            for path in reversed(paths):
                existed, original_size = snapshots[path]

                try:
                    if existed:
                        with path.open("r+b") as file:
                            file.truncate(original_size)
                    elif path.exists():
                        path.unlink()

                except OSError as rollback_error:
                    rollback_errors.append(rollback_error)

            if rollback_errors:
                raise OSError(
                    "Evidence storage failed and rollback was incomplete."
                ) from rollback_errors[0]

            raise

    def get_all_evidence(self) -> list[EvidenceRecord]:
        entries = self._read_entries(self.storage_path)

        records = []
        previous_hash = GENESIS_HASH
        seen_ids = set()

        for position, entry in enumerate(entries, start=1):
            required_fields = {
                "evidence",
                "previous_hash",
                "entry_hash",
            }

            if set(entry.keys()) != required_fields:
                raise ValueError(
                    f"Invalid ledger structure at entry {position}."
                )

            try:
                record = EvidenceRecord.model_validate(
                    entry["evidence"]
                )
            except Exception as error:
                raise ValueError(
                    f"Invalid evidence record at entry {position}."
                ) from error

            if record.evidence_id in seen_ids:
                raise ValueError(
                    f"Duplicate evidence ID at entry {position}."
                )

            seen_ids.add(record.evidence_id)

            if not verify_sha256(
                record.content,
                record.content_hash,
            ):
                raise ValueError(
                    f"Evidence content integrity failed: "
                    f"{record.evidence_id}"
                )

            if entry["previous_hash"] != previous_hash:
                raise ValueError(
                    f"Hash-chain link failed at entry {position}."
                )

            expected_hash = self._calculate_entry_hash(
                record,
                previous_hash,
            )

            if entry["entry_hash"] != expected_hash:
                raise ValueError(
                    f"Entry hash verification failed at entry {position}."
                )

            records.append(record)
            previous_hash = entry["entry_hash"]

        return records

    def add_provenance(
        self,
        provenance: EvidenceProvenance,
    ) -> None:
        evidence_ids = {
            record.evidence_id
            for record in self.get_all_evidence()
        }

        if provenance.evidence_id not in evidence_ids:
            raise ValueError(
                "Cannot store provenance for unknown evidence."
            )

        existing_records = self.get_all_provenance()

        existing_ids = {
            record.evidence_id
            for record in existing_records
        }

        if provenance.evidence_id in existing_ids:
            raise ValueError(
                "Provenance already exists for this evidence."
            )

        entries = self._read_entries(self.provenance_path)

        previous_hash = (
            entries[-1]["entry_hash"]
            if entries
            else GENESIS_HASH
        )

        entry_hash = self._calculate_provenance_hash(
            provenance,
            previous_hash,
        )

        entry = {
            "provenance": provenance.model_dump(mode="json"),
            "previous_hash": previous_hash,
            "entry_hash": entry_hash,
        }

        with self.provenance_path.open(
            "a",
            encoding="utf-8",
        ) as file:
            file.write(self._canonical_json(entry) + "\n")

    def get_all_provenance(self) -> list[EvidenceProvenance]:
        entries = self._read_entries(self.provenance_path)

        records = []
        previous_hash = GENESIS_HASH
        seen_ids = set()

        for position, entry in enumerate(entries, start=1):
            required_fields = {
                "provenance",
                "previous_hash",
                "entry_hash",
            }

            if set(entry.keys()) != required_fields:
                raise ValueError(
                    f"Invalid provenance ledger structure at entry {position}."
                )

            try:
                record = EvidenceProvenance.model_validate(
                    entry["provenance"]
                )
            except Exception as error:
                raise ValueError(
                    f"Invalid provenance record at entry {position}."
                ) from error

            if record.evidence_id in seen_ids:
                raise ValueError(
                    f"Duplicate provenance record at entry {position}."
                )

            seen_ids.add(record.evidence_id)

            if entry["previous_hash"] != previous_hash:
                raise ValueError(
                    f"Provenance hash-chain link failed at entry {position}."
                )

            expected_hash = self._calculate_provenance_hash(
                record,
                previous_hash,
            )

            if entry["entry_hash"] != expected_hash:
                raise ValueError(
                    f"Provenance entry hash verification failed at entry {position}."
                )

            records.append(record)
            previous_hash = entry["entry_hash"]

        # Check that every provenance record references existing evidence.
        evidence_ids = {
            evidence.evidence_id
            for evidence in self.get_all_evidence()
        }

        for provenance in records:
            if provenance.evidence_id not in evidence_ids:
                raise ValueError(
                    "Provenance references unknown evidence: "
                    f"{provenance.evidence_id}"
                )

        return records

    def get_provenance(
        self,
        evidence_id: str,
    ) -> EvidenceProvenance | None:
        for record in self.get_all_provenance():
            if record.evidence_id == evidence_id:
                return record

        return None
