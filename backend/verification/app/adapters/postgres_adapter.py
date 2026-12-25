
from backend.verification.app.gateway.database import execute_readonly_query
from backend.verification.app.evidence.collector import EvidenceCollector
from backend.verification.app.evidence.ledger import EvidenceLedger


def collect_incident_logs(
    incident_id: str,
    collector: EvidenceCollector,
    ledger: EvidenceLedger,
) -> dict:
    """
    Fetch PostgreSQL logs for an incident, process them through
    the existing EvidenceCollector, and store evidence and
    provenance in the existing EvidenceLedger.
    """

    if not incident_id or not incident_id.strip():
        raise ValueError("incident_id cannot be empty.")

    query = """
        SELECT
            log_id,
            incident_id,
            source_type,
            source_reference,
            event_time,
            content,
            severity
        FROM application_logs
        WHERE incident_id = %s
        ORDER BY event_time ASC, log_id ASC
    """

    rows = execute_readonly_query(query, (incident_id,))

    # Find previously collected PostgreSQL log references.
    existing_provenance = ledger.get_all_provenance()

    existing_references = {
        record.source_reference
        for record in existing_provenance
    }

    collected = []
    skipped = 0

    for row in rows:
        database_reference = (
            f"postgres:public.application_logs:{row['log_id']}"
        )

        # Prevent collecting the same database log twice.
        if database_reference in existing_references:
            skipped += 1
            continue

        evidence = collector.collect(
            incident_id=row["incident_id"],
            source_type=row["source_type"],
            source_reference=database_reference,
            event_time=row["event_time"],
            content=row["content"],
            collection_method="postgresql_readonly_adapter",
            collector_identity="causalpin-member2",
            source_metadata={
                "database": "causalpin",
                "table": "public.application_logs",
                "database_log_id": row["log_id"],
                "original_source_reference": row["source_reference"],
                "severity": row["severity"],
            },
        )

        provenance = collector.get_provenance(evidence.evidence_id)

        if provenance is None:
            raise RuntimeError(
                f"Provenance missing for evidence {evidence.evidence_id}"
            )

        # Save evidence first, then its provenance.
        ledger.add_evidence_with_provenance(
            evidence,
            provenance,
        )

        collected.append(evidence.evidence_id)
        existing_references.add(database_reference)

    return {
        "incident_id": incident_id,
        "database_logs_found": len(rows),
        "evidence_collected": len(collected),
        "duplicates_skipped": skipped,
        "evidence_ids": collected,
    }
