"""Round 1 diagnosis view derived only from a completed investigation."""

from __future__ import annotations

from typing import Any


def build_diagnosis(detail: dict[str, Any]) -> dict[str, Any]:
    incident = detail.get("incident") or {}
    evidence = detail.get("evidence") or []
    evidence_ids = {item.get("evidence_id") for item in evidence}
    verified = {tuple(edge) for edge in detail.get("verified_edges", [])}
    causes = [
        {
            "hypothesis": claim["hypothesis"],
            "domain": claim["domain"],
            "failure_class": claim["failure_class"],
            "cause": claim["from_node"],
            "effect": claim["to_node"],
            "confidence": claim.get("confidence"),
            "evidence_ids": [item for item in claim.get("evidence_ids", []) if item in evidence_ids],
        }
        for claim in detail.get("claims", [])
        if (claim["from_node"], claim["to_node"]) in verified
    ]
    timeline = sorted(
        [
            {
                "time_utc": item["event_time"],
                "evidence_id": item["evidence_id"],
                "source": item.get("source_reference", "unknown"),
            }
            for item in evidence
            if item.get("event_time") and item.get("evidence_id")
        ],
        key=lambda item: (item["time_utc"], item["evidence_id"]),
    )
    hypotheses = [
        {
            "hypothesis": candidate["hypothesis"],
            "status": "verified" if any(
                cause["hypothesis"] == candidate["hypothesis"] for cause in causes
            ) else "unverified",
            "evidence_ids": [item for item in candidate.get("evidence_ids", []) if item in evidence_ids],
        }
        for finding in detail.get("specialist_findings", [])
        for candidate in finding.get("candidate_root_causes", [])
    ]
    hypotheses.extend(
        {
            "hypothesis": item["hypothesis"],
            "status": "ruled_out",
            "evidence_ids": [
                value for value in item.get("rejected_by_evidence_ids", []) if value in evidence_ids
            ],
            "reason": item.get("reason", ""),
        }
        for item in detail.get("ruled_out_hypotheses", [])
    )
    missing = [item.get("needed_evidence", item.get("hint", "")) for item in detail.get("missing_evidence_cards", [])]
    if not incident.get("dependencies"):
        missing.append("Verified upstream and downstream dependency map")
    if not incident.get("impact") and not incident.get("sla_breach"):
        missing.append("Business impact and SLA evidence for severity assessment")
    if detail.get("is_false_alarm"):
        missing.append("Independent recovery and downstream-health source records")
    severity = incident.get("severity") or "undetermined"
    return {
        "schema_version": "round1.v1",
        "run_id": detail["run_id"],
        "status": detail["status"],
        "summary": detail.get("summary", ""),
        "initial_signal": incident,
        "classification": {
            "domains": sorted({item.get("domain", "") for item in detail.get("claims", []) if item.get("domain")}),
            "failure_classes": sorted({item.get("failure_class", "") for item in detail.get("specialist_findings", []) if item.get("failure_class")}),
            "severity": severity,
            "severity_basis": "reported by input" if incident.get("severity") else "No supported impact or SLA data to grade severity",
            "first_affected_component": incident.get("service") or "unknown",
            "first_affected_component_basis": "reported by initial signal; earliest affected component not independently established",
        },
        "impact": {
            "reported": incident.get("impact"),
            "sla_breach": incident.get("sla_breach"),
            "upstream_dependencies": (incident.get("dependencies") or {}).get("upstream", []) if isinstance(incident.get("dependencies"), dict) else [],
            "downstream_dependencies": (incident.get("dependencies") or {}).get("downstream", []) if isinstance(incident.get("dependencies"), dict) else [],
            "dependency_basis": "reported by input; unverified" if incident.get("dependencies") else "not available",
        },
        "investigation_activities": detail.get("reasoning_trace", []),
        "evidence": evidence,
        "timeline": timeline,
        "hypotheses": hypotheses,
        "diagnosis": {
            "symptom": incident.get("symptom", detail.get("summary", "")),
            "root_causes": causes,
            "causal_relationships": detail.get("causal_relationships", []),
            "confidence": detail.get("confidence", 0.0),
            "missing_evidence": list(dict.fromkeys(missing)),
            "limitations": [
                "Time order alone does not establish causation",
                *(["False-alarm decision uses alert-provided recovery metrics; source verification is still needed"] if detail.get("is_false_alarm") else []),
            ],
        },
        "usage": detail.get("usage", {}),
        "security_audit": detail.get("security_audit", []),
    }


def render_markdown(diagnosis: dict[str, Any]) -> str:
    classification = diagnosis["classification"]
    result = diagnosis["diagnosis"]
    lines = [
        f"# Incident diagnosis: {diagnosis['run_id']}",
        "",
        f"**Status:** {diagnosis['status']} | **Confidence:** {result['confidence']:.2f} | **Severity:** {classification['severity']}",
        "",
        f"**What broke:** {result['symptom']}",
        "",
        "**Why:** " + ("; ".join(item["hypothesis"] for item in result["root_causes"]) or "Unresolved; evidence is insufficient."),
        "",
        "## Classification and impact",
        "",
        f"- Domains: {', '.join(classification['domains']) or 'undetermined'}",
        f"- Failure classes: {', '.join(classification['failure_classes']) or 'undetermined'}",
        f"- First affected component: {classification['first_affected_component']}",
        f"- Severity basis: {classification['severity_basis']}",
        "",
        "## Verified causes",
        "",
    ]
    lines += [f"- {item['cause']} → {item['effect']}: {item['hypothesis']} (evidence: {', '.join(item['evidence_ids'])})" for item in result["root_causes"]] or ["- None verified."]
    lines += ["", "## Hypotheses", ""]
    lines += [f"- {item['status']}: {item['hypothesis']} (evidence: {', '.join(item['evidence_ids']) or 'none'})" for item in diagnosis["hypotheses"]] or ["- None recorded."]
    lines += ["", "## Timeline", ""]
    lines += [f"- {item['time_utc']}: [{item['evidence_id']}](#{item['evidence_id']})" for item in diagnosis["timeline"]] or ["- No timestamped evidence retrieved."]
    lines += ["", "## Evidence", ""]
    lines += [f"### {item['evidence_id']}\n\nSource: {item.get('source_reference', 'unknown')}\n\n{item.get('content', '')}" for item in diagnosis["evidence"]] or ["No evidence retrieved."]
    lines += ["", "## Missing evidence and limits", ""]
    lines += [f"- {item}" for item in result["missing_evidence"] + result["limitations"]]
    lines += ["", "## Usage", "", f"- Tool calls: {diagnosis['usage'].get('tool_calls', 0)}", f"- External model calls: {diagnosis['usage'].get('external_model_calls', 0)}"]
    return "\n".join(lines) + "\n"
