
from datetime import datetime, timezone

from backend.verification.app.evidence.models import EvidenceRecord
from backend.verification.app.evidence.hashing import calculate_sha256
from backend.verification.app.evidence.provenance import EvidenceProvenance
from backend.verification.app.security.security_pipeline import SecurityPipeline


class EvidenceCollector:
    def __init__(self):
        self.security_pipeline = SecurityPipeline()
        self.provenance_records: dict[str, EvidenceProvenance] = {}

    def _sanitize_metadata(self, metadata):
        """Mask sensitive text in metadata without changing its structure."""
        if isinstance(metadata, dict):
            return {
                key: self._sanitize_metadata(value)
                for key, value in metadata.items()
            }

        if isinstance(metadata, list):
            return [
                self._sanitize_metadata(value)
                for value in metadata
            ]

        if isinstance(metadata, tuple):
            return tuple(
                self._sanitize_metadata(value)
                for value in metadata
            )

        if isinstance(metadata, str):
            return self.security_pipeline.masker.mask_sensitive_data(metadata)

        return metadata

    def collect(
        self,
        incident_id: str,
        source_type: str,
        source_reference: str,
        event_time: datetime,
        content: str,
        collection_method: str = "direct_collection",
        collector_identity: str = "causalpin-member2",
        source_metadata: dict | None = None,
    ) -> EvidenceRecord:

        # Step 1: Validate and sanitize incoming evidence.
        security_result = self.security_pipeline.process(content)

        sanitized_content = security_result.sanitized_text

        # Step 2: Calculate the hash of sanitized evidence.
        content_hash = calculate_sha256(sanitized_content)

        # Step 3: Determine the evidence trust status.
        trust_status = (
            "suspicious"
            if security_result.suspicious
            else "untrusted"
        )

        # Step 4: Create the evidence record.
        evidence = EvidenceRecord(
            incident_id=incident_id,
            source_type=source_type,
            source_reference=source_reference,
            event_time=event_time,
            collected_at=datetime.now(timezone.utc),
            content=sanitized_content,
            trust_status=trust_status,
            content_hash=content_hash,
        )

        # Step 5: Sanitize metadata before storing provenance.
        sanitized_metadata = self._sanitize_metadata(
            source_metadata or {}
        )

        # Step 6: Create provenance information.
        provenance = EvidenceProvenance(
            evidence_id=evidence.evidence_id,
            source_type=source_type,
            source_reference=source_reference,
            collection_method=collection_method,
            collector_identity=collector_identity,
            collected_at=evidence.collected_at,
            source_timestamp=event_time,
            source_metadata=sanitized_metadata,
        )

        # Step 7: Associate provenance with the evidence.
        self.provenance_records[evidence.evidence_id] = provenance

        return evidence

    def get_provenance(
        self,
        evidence_id: str,
    ) -> EvidenceProvenance | None:

        return self.provenance_records.get(evidence_id)
