from __future__ import annotations

from .contracts import MemoryPlaybook, RuledOutHypothesis
from .gateway_client import GatewayClient


def falsify_memory(gateway: GatewayClient, symptoms: list[str], domain: str) -> tuple[list[MemoryPlaybook], list[RuledOutHypothesis]]:
    accepted: list[MemoryPlaybook] = []
    ruled_out: list[RuledOutHypothesis] = []
    for playbook in gateway.query_incident_memory(symptoms, domain):
        evidence = gateway.fetch_evidence(playbook.falsifier_tool, playbook.falsifier_params)
        live_text = evidence.redacted_content.lower()
        supports_live_evidence = evidence.status == "OK" and not any(
            term in live_text for term in ("healthy", "recovered", "contradicts", "stale")
        )
        if supports_live_evidence:
            accepted.append(playbook)
        else:
            ruled_out.append(RuledOutHypothesis(
                hypothesis=playbook.precondition,
                rejected_by_evidence_ids=[evidence.evidence_id] if evidence.status == "OK" else [],
                reason="REJECTED_BY_LIVE_EVIDENCE",
            ))
    return accepted, ruled_out
