
from collections import defaultdict, deque

from member2.app.evidence.ledger import EvidenceLedger
from member2.app.verifier.models import (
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
    unrelated cycle.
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

    def verify(self, request: ProofRequest) -> ProofResult:

        evidence_records = self.ledger.get_all_evidence()

        evidence_by_id = {
            evidence.evidence_id: evidence
            for evidence in evidence_records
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

            cause = claim.cause.strip().casefold()
            effect = claim.effect.strip().casefold()

            if (cause, effect) in cyclic_edges:
                reasons.append(
                    "Claim belongs to a causal cycle."
                )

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

                if evidence.event_time > evidence.collected_at:
                    reasons.append(
                        f"Evidence {evidence_id} has an event time "
                        "later than its collection time."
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
