
from collections import defaultdict, deque
from datetime import datetime, timedelta
import math

from backend.verification.app.evidence.ledger import EvidenceLedger
from backend.verification.app.verifier.models import (
    ProofRequest,
    ProofResult,
    ClaimVerification,
)


class ProofVerificationEngine:
    """
    Deterministic verifier for causal claims.

    Checks:
    1. Evidence existence.
    2. Incident ownership.
    3. Missing evidence.
    4. Suspicious evidence.
    5. Basic timestamp consistency.
    6. Cycles in the causal graph.

    Claims involved in a cycle are rejected individually.
    Independent claims are not rejected because of an
    unrelated cycle. Timestamp ordering is a necessary consistency check;
    this engine does not infer a causal mechanism from time ordering alone.
    """

    def __init__(self, ledger: EvidenceLedger):
        self.ledger = ledger

    @staticmethod
    def _find_cyclic_edges(claims) -> set[tuple[str, str]]:
        """
        Return directed edges that belong to a cycle.
        """

        graph = defaultdict(set)
        edges = set()

        for claim in claims:
            cause = claim.cause.strip().casefold()
            effect = claim.effect.strip().casefold()

            graph[cause].add(effect)
            edges.add((cause, effect))

        cyclic_edges = set()

        for source, destination in edges:
            visited = set()
            queue = deque([destination])

            while queue:
                current = queue.popleft()

                if current == source:
                    cyclic_edges.add((source, destination))
                    break

                if current in visited:
                    continue

                visited.add(current)
                queue.extend(graph[current] - visited)

        return cyclic_edges

    @staticmethod
    def _validate_timestamps(evidence) -> str | None:
        event_time = evidence.event_time
        collected_at = evidence.collected_at

        if not isinstance(event_time, datetime):
            return "Evidence has an invalid event timestamp."
        if not isinstance(collected_at, datetime):
            return "Evidence has an invalid collection timestamp."
        if event_time.tzinfo is None or event_time.utcoffset() is None:
            return "Evidence event timestamp is missing timezone information."
        if collected_at.tzinfo is None or collected_at.utcoffset() is None:
            return "Evidence collection timestamp is missing timezone information."

        try:
            if event_time > collected_at:
                return "Evidence event time is later than its collection time."
        except (TypeError, ValueError, OverflowError):
            return "Evidence timestamps could not be compared."
        return None

    def verify(self, request: ProofRequest) -> ProofResult:

        evidence_records = self.ledger.get_all_evidence()

        evidence_by_id = {
            evidence.evidence_id: evidence
            for evidence in evidence_records
        }
        provenance_by_id = {
            provenance.evidence_id: provenance
            for provenance in getattr(self.ledger, "get_all_provenance", lambda: [])()
        }
        temporal_by_claim = {
            relationship.claim_id: relationship
            for relationship in request.temporal_relationships
        }

        verified_claims = []
        rejected_claims = []
        all_missing_evidence = set()
        errors = []

        cyclic_edges = self._find_cyclic_edges(request.claims)

        if cyclic_edges:
            errors.append(
                "Causal graph contains a cycle."
            )

        for claim in request.claims:

            supported_ids = []
            missing_ids = []
            reasons = []
            relationship = temporal_by_claim.get(claim.claim_id)

            cause = claim.cause.strip().casefold()
            effect = claim.effect.strip().casefold()

            if (cause, effect) in cyclic_edges:
                reasons.append(
                    "Claim belongs to a causal cycle."
                )

            if relationship is not None:
                if (
                    relationship.cause.strip().casefold() != cause
                    or relationship.effect.strip().casefold() != effect
                ):
                    reasons.append("Temporal relationship labels do not match the causal claim.")
                if relationship.cause_event_id not in relationship.cause_evidence_ids:
                    reasons.append("Cause event is not included in its source evidence.")
                if relationship.effect_event_id not in relationship.effect_evidence_ids:
                    reasons.append("Effect event is not included in its source evidence.")
                if (
                    relationship.cause_event_time + timedelta(seconds=relationship.cause_uncertainty_seconds)
                    >= relationship.effect_event_time - timedelta(seconds=relationship.effect_uncertainty_seconds)
                ):
                    reasons.append("Source timestamps do not establish cause before effect.")
                if (
                    relationship.cause_event_time > relationship.cause_collected_at
                    or relationship.effect_event_time > relationship.effect_collected_at
                ):
                    reasons.append("A source event occurred after its collection time.")

                for evidence_id, event_time, collected_at, timestamp_source in (
                    (
                        relationship.cause_event_id,
                        relationship.cause_event_time,
                        relationship.cause_collected_at,
                        relationship.cause_timestamp_provenance,
                    ),
                    (
                        relationship.effect_event_id,
                        relationship.effect_event_time,
                        relationship.effect_collected_at,
                        relationship.effect_timestamp_provenance,
                    ),
                ):
                    source = evidence_by_id.get(evidence_id)
                    provenance = provenance_by_id.get(evidence_id)
                    if source is None or provenance is None:
                        reasons.append(f"Temporal source {evidence_id} is missing from the evidence ledger.")
                        continue
                    if source.incident_id != request.incident_id:
                        reasons.append(f"Temporal source {evidence_id} belongs to another incident.")
                    if source.trust_status == "suspicious":
                        reasons.append(f"Temporal source {evidence_id} is marked suspicious.")
                    if source.event_time != event_time or source.collected_at != collected_at:
                        reasons.append(f"Temporal source {evidence_id} timestamps do not match the ledger.")
                    if provenance.source_timestamp != event_time:
                        reasons.append(f"Temporal source {evidence_id} provenance timestamp does not match.")
                    if (
                        provenance.source_reference != source.source_reference
                        or provenance.collected_at != source.collected_at
                    ):
                        reasons.append(f"Temporal source {evidence_id} provenance record does not match.")
                    if provenance.source_metadata.get("timestamp_source") != timestamp_source:
                        reasons.append(f"Temporal source {evidence_id} timestamp provenance does not match.")

                phase_boundaries: dict[str, list[tuple[float, str]]] = {"cause": [], "effect": []}
                phase_metadata = (
                    (
                        "cause",
                        relationship.cause_evidence_ids,
                        relationship.cause_event_id,
                        relationship.cause_event_time,
                        relationship.cause_collected_at,
                        relationship.cause_timestamp_provenance,
                        relationship.cause_uncertainty_seconds,
                        1,
                    ),
                    (
                        "effect",
                        relationship.effect_evidence_ids,
                        relationship.effect_event_id,
                        relationship.effect_event_time,
                        relationship.effect_collected_at,
                        relationship.effect_timestamp_provenance,
                        relationship.effect_uncertainty_seconds,
                        -1,
                    ),
                )
                for (
                    phase,
                    evidence_ids,
                    boundary_id,
                    boundary_time,
                    boundary_collected_at,
                    timestamp_source,
                    boundary_uncertainty,
                    direction,
                ) in phase_metadata:
                    for evidence_id in evidence_ids:
                        source = evidence_by_id.get(evidence_id)
                        provenance = provenance_by_id.get(evidence_id)
                        if source is None or provenance is None:
                            reasons.append(f"{phase.title()} temporal source {evidence_id} is missing from the ledger.")
                            continue
                        metadata = provenance.source_metadata
                        try:
                            uncertainty = float(metadata.get("timestamp_uncertainty_seconds", 0.0))
                        except (TypeError, ValueError):
                            reasons.append(f"{phase.title()} temporal source {evidence_id} has invalid uncertainty metadata.")
                            continue
                        if not math.isfinite(uncertainty) or uncertainty < 0:
                            reasons.append(f"{phase.title()} temporal source {evidence_id} has invalid uncertainty metadata.")
                            continue
                        if source.incident_id != request.incident_id:
                            reasons.append(f"{phase.title()} temporal source {evidence_id} belongs to another incident.")
                        if source.trust_status == "suspicious":
                            reasons.append(f"{phase.title()} temporal source {evidence_id} is suspicious.")
                        if (
                            source.event_time > source.collected_at
                            or provenance.source_timestamp != source.event_time
                            or provenance.collected_at != source.collected_at
                            or provenance.source_reference != source.source_reference
                            or metadata.get("timestamp_source") != timestamp_source
                        ):
                            reasons.append(f"{phase.title()} temporal source {evidence_id} does not match its ledger provenance.")
                        if evidence_id == boundary_id and (
                            source.event_time != boundary_time
                            or source.collected_at != boundary_collected_at
                            or uncertainty != boundary_uncertainty
                        ):
                            reasons.append(f"{phase.title()} boundary timestamp does not match its source record.")
                        offset = uncertainty if direction > 0 else -uncertainty
                        phase_boundaries[phase].append((
                            source.event_time.timestamp() + offset,
                            evidence_id,
                        ))

                if phase_boundaries["cause"] and phase_boundaries["effect"]:
                    cause_boundary = max(phase_boundaries["cause"], key=lambda item: item[0])
                    effect_boundary = min(phase_boundaries["effect"], key=lambda item: item[0])
                    if cause_boundary[0] >= effect_boundary[0]:
                        reasons.append("All source timestamps do not establish cause before effect.")
                    if cause_boundary[1] != relationship.cause_event_id:
                        reasons.append("Cause boundary is not the latest source event.")
                    if effect_boundary[1] != relationship.effect_event_id:
                        reasons.append("Effect boundary is not the earliest source event.")

            if not claim.evidence_ids:
                reasons.append(
                    "Claim has no supporting evidence."
                )

            for evidence_id in claim.evidence_ids:

                evidence = evidence_by_id.get(evidence_id)

                if evidence is None:
                    missing_ids.append(evidence_id)
                    all_missing_evidence.add(evidence_id)

                    reasons.append(
                        f"Evidence {evidence_id} does not exist."
                    )
                    continue

                if evidence.incident_id != request.incident_id:
                    reasons.append(
                        f"Evidence {evidence_id} belongs to another incident."
                    )
                    continue

                if evidence.trust_status == "suspicious":
                    reasons.append(
                        f"Evidence {evidence_id} is marked suspicious."
                    )
                    continue

                timestamp_error = self._validate_timestamps(evidence)
                if timestamp_error:
                    reasons.append(
                        f"Evidence {evidence_id}: {timestamp_error}"
                    )
                    continue

                supported_ids.append(evidence_id)

            if not reasons and supported_ids:
                verified_claims.append(
                    ClaimVerification(
                        claim_id=claim.claim_id,
                        status="verified",
                        reason="All deterministic checks passed.",
                        supported_evidence_ids=supported_ids,
                    )
                )

            else:
                rejected_claims.append(
                    ClaimVerification(
                        claim_id=claim.claim_id,
                        status="rejected",
                        reason=" ".join(reasons),
                        supported_evidence_ids=supported_ids,
                        missing_evidence_ids=missing_ids,
                    )
                )

        if verified_claims and not rejected_claims:
            overall_status = "verified"

        elif verified_claims:
            overall_status = "partially_verified"

        else:
            overall_status = "rejected"

        return ProofResult(
            incident_id=request.incident_id,
            status=overall_status,
            verified_claims=verified_claims,
            rejected_claims=rejected_claims,
            missing_evidence=sorted(all_missing_evidence),
            errors=errors,
        )
