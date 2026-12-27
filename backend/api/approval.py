"""Evidence-grounded, non-executing Round 2 recommendations."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any


# Strategies are reusable by failure class. They never contain incident IDs,
# repository paths, inferred commands, or an instruction to execute a change.
STRATEGIES: dict[str, dict[str, Any]] = {
    "data_pipeline_failure": {
        "kind": "pipeline_configuration",
        "change": "Correct the failing pipeline stage or its upstream input contract after comparing the cited execution records with the last known healthy run.",
        "risk": "A changed pipeline may reprocess, omit, or duplicate records.",
        "validate": "Run the affected pipeline in an isolated environment and reconcile row counts, freshness, and downstream outputs against a known good window.",
        "rollback": "Restore the last verified pipeline configuration and replay only the bounded affected window after operator review.",
    },
    "schema_contract_change": {
        "kind": "data_contract",
        "change": "Align the producer and consumer schema contract for the verified mismatch, with a compatibility migration where needed.",
        "risk": "A schema change can break other consumers or silently coerce data.",
        "validate": "Run contract tests for every known consumer and compare representative records before and after the proposed migration.",
        "rollback": "Restore the previous compatible schema or route consumers to the last known good version.",
    },
    "sql_transformation_error": {
        "kind": "sql_change",
        "change": "Review the cited transformation and propose the smallest SQL correction that restores the intended business rule.",
        "risk": "A query correction can change historical totals and downstream reports.",
        "validate": "Run the proposed query against a read-only snapshot and compare row counts, keys, null rates, and business totals with the accepted baseline.",
        "rollback": "Revert the SQL artifact to the last reviewed version and restore affected derived outputs from a verified source.",
    },
    "semantic_drift": {
        "kind": "semantic_contract",
        "change": "Restore the documented unit, currency, or business meaning of the affected field and add an explicit semantic assertion.",
        "risk": "Correcting semantics may alter dashboards and previously published figures.",
        "validate": "Compare units and business totals across source, transformation, and consumer views for representative time windows.",
        "rollback": "Return consumers to the previous contract while preserving both versions for reconciliation.",
    },
    "gcp_degradation_config": {
        "kind": "cloud_configuration",
        "change": "Review the verified service degradation or configuration delta and prepare a scoped cloud configuration correction.",
        "risk": "A cloud configuration change can affect availability, quotas, and cost.",
        "validate": "Validate the proposed setting in a non-production project and compare service health, quota, and latency metrics.",
        "rollback": "Restore the recorded previous configuration through the normal change process.",
    },
    "auth_permission_connectivity": {
        "kind": "identity_or_network",
        "change": "Repair the verified identity, permission, credential, or connectivity fault using least privilege and the normal rotation process.",
        "risk": "Permission changes can broaden access or interrupt dependent services.",
        "validate": "Verify the intended principal can perform only the required read or service action, then check dependent service health.",
        "rollback": "Restore the previous approved policy or credential version and revoke the superseded access path.",
    },
    "infrastructure_config_change": {
        "kind": "infrastructure_configuration",
        "change": "Prepare a scoped correction to the verified infrastructure setting or dependency capacity issue.",
        "risk": "Capacity or configuration changes may cause restarts, cost changes, or a wider outage.",
        "validate": "Test the proposed configuration under representative load and monitor saturation, error rate, and failover behaviour.",
        "rollback": "Restore the last known healthy configuration and verify service recovery through the standard change process.",
    },
    "api_failure": {
        "kind": "api_or_dependency",
        "change": "Correct the verified API or dependency failure with a bounded retry, rate-limit, or contract change appropriate to the cited evidence.",
        "risk": "Retry or limit changes can amplify traffic and shift load to another dependency.",
        "validate": "Replay representative requests in staging and compare error rate, latency, and dependency saturation.",
        "rollback": "Restore the previous API release or configuration and confirm error rates return to baseline.",
    },
    "data_quality": {
        "kind": "data_quality_control",
        "change": "Correct the verified source-data anomaly and add a validation rule at the earliest trustworthy boundary.",
        "risk": "A correction can overwrite legitimate source values or alter business reporting.",
        "validate": "Reconcile affected keys and totals with the source of record before releasing corrected outputs.",
        "rollback": "Restore the original source snapshot and retain an audit trail of corrected records.",
    },
    "framework_application_defect": {
        "kind": "application_code",
        "change": "Prepare a minimal application or framework fix for the verified failing contract, with a regression test.",
        "risk": "A code change can introduce regressions in adjacent user flows.",
        "validate": "Run the focused regression test, integration tests, and a staging smoke test for affected flows.",
        "rollback": "Revert the proposed commit or redeploy the last verified application build.",
    },
}


def build_approval_package(detail: dict[str, Any]) -> dict[str, Any]:
    """Build advice only from verified, same-run evidence references."""
    evidence_ids = {item.get("evidence_id") for item in detail.get("evidence", [])}
    evidence_by_id = {item.get("evidence_id"): item for item in detail.get("evidence", [])}
    incident = detail.get("incident") or {}
    actions = []
    for claim in detail.get("root_causes", []):
        cited = [item for item in claim.get("evidence_ids", []) if item in evidence_ids]
        if not cited or not claim.get("claim_id"):
            continue
        strategy = STRATEGIES.get(claim.get("failure_class"))
        if strategy is None:
            strategy = {
                "kind": "engineering_review",
                "change": "Inspect the verified causal component and prepare the smallest corrective change supported by the cited source records.",
                "risk": "The change impact is not fully known for this failure class.",
                "validate": "Reproduce the failure in an isolated environment and verify that the proposed change resolves it without affecting dependent components.",
                "rollback": "Restore the last verified state through the normal change process.",
            }
        reported_location = next(
            (str(incident[key]).strip() for key in ("file_path", "config_path", "repository") if incident.get(key)),
            None,
        )
        proposed_change = strategy["change"]
        for evidence_id in cited:
            try:
                source_event = json.loads(str(evidence_by_id[evidence_id].get("content", "")))
            except (TypeError, ValueError):
                continue
            if not isinstance(source_event, dict):
                continue
            config_ref = source_event.get("config_ref")
            selected_column = source_event.get("selected_column")
            source_table = source_event.get("source_table")
            if all(isinstance(value, str) and 0 < len(value) <= 120 for value in (config_ref, selected_column, source_table)):
                reported_location = reported_location or config_ref
                proposed_change = (
                    f"Review {config_ref}: the failing run selected {selected_column} from {source_table}. "
                    f"Compare the current schema with the last healthy run, then propose the smallest compatible column or contract correction."
                )
                break
        actions.append({
            "action_id": hashlib.sha256(f"{detail['run_id']}:{claim['claim_id']}".encode()).hexdigest()[:20],
            "kind": strategy["kind"],
            "target_component": claim.get("from_node") or detail.get("service", "unknown"),
            "reported_location": reported_location,
            "location_verified": False,
            "proposed_change": proposed_change,
            "justification": claim.get("hypothesis", "Verified causal finding"),
            "risks": [strategy["risk"]],
            "affected_components": sorted({detail.get("service", "unknown"), claim.get("to_node", "unknown")}),
            "validation_plan": [strategy["validate"]],
            "rollback_plan": [strategy["rollback"]],
            "claim_id": claim["claim_id"],
            "evidence_ids": cited,
            "execution_status": "NOT_APPLIED",
        })
    ready = bool(actions) and detail.get("status") in {"DIAGNOSED", "DIAGNOSED_WITH_GAPS"}
    package = {
        "schema_version": "round2.v1",
        "run_id": detail["run_id"],
        "created_at": detail.get("created_at") or datetime.now(timezone.utc).isoformat(),
        "incident": {
            "service": detail.get("service", "unknown"),
            "summary": detail.get("summary", ""),
            "status": detail.get("status", "INCONCLUSIVE"),
            "confidence": min(float(detail.get("confidence", 0.0)), 0.85),
            "report_sha256": detail.get("report_sha256", ""),
        },
        "recommendation_status": "READY_FOR_REVIEW" if ready else "NEEDS_MORE_EVIDENCE",
        "actions": actions if ready else [],
        "missing_evidence": [item.get("needed_evidence", item.get("hint", "")) for item in detail.get("missing_evidence_cards", [])],
        "approval": {"status": "AWAITING_REVIEW" if ready else "BLOCKED_INSUFFICIENT_EVIDENCE", "decision": None},
        "execution_boundary": "Advisory only. Approval records a human decision and never executes a change.",
    }
    package["package_sha256"] = hashlib.sha256(
        json.dumps(package, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return package


def render_approval_markdown(package: dict[str, Any]) -> str:
    incident = package["incident"]
    lines = [
        f"# Approval package: {package['run_id']}", "",
        f"**Status:** {incident['status']} · **Confidence:** {incident['confidence']:.2f} · **Review:** {package['approval']['status']}",
        "", f"**What broke:** {incident['summary']}", "",
        "**Recommended change:** " + (package["actions"][0]["proposed_change"] if package["actions"] else "Investigate further before proposing a change."),
        "", "## Proposed actions", "",
    ]
    for action in package["actions"]:
        lines += [
            f"### {action['kind']} · {action['target_component']}", "",
            f"- Proposed change (not applied): {action['proposed_change']}",
            f"- Why: {action['justification']}",
            f"- Evidence: {', '.join(action['evidence_ids'])}",
            f"- Reported location (unverified): {action['reported_location'] or 'not supplied'}",
            f"- Affected components: {', '.join(action['affected_components'])}",
            *[f"- Risk: {risk}" for risk in action["risks"]],
            *[f"- Validation: {step}" for step in action["validation_plan"]],
            *[f"- Rollback: {step}" for step in action["rollback_plan"]], "",
        ]
    lines += ["## Missing evidence", ""]
    lines += [f"- {item}" for item in package["missing_evidence"]] or ["- None recorded."]
    lines += ["", "## Human decision", "", f"- Status: {package['approval']['status']}"]
    if package["approval"]["decision"]:
        decision = package["approval"]["decision"]
        lines += [f"- Decision: {decision['choice']}", f"- Reviewer: {decision['actor_name']} ({decision['actor_role']})", f"- Comment: {decision['comment']}"]
    lines += ["", f"**Execution boundary:** {package['execution_boundary']}", ""]
    return "\n".join(lines)


def challenge_approval_package(package: dict[str, Any], excluded_evidence_ids: list[str]) -> dict[str, Any]:
    """Show which recommendations depend on withheld evidence without changing the run."""
    known_ids = {value for action in package["actions"] for value in action["evidence_ids"]}
    excluded = set(excluded_evidence_ids)
    if not excluded or len(excluded) > 10 or not excluded.issubset(known_ids):
        raise ValueError("Select one to ten evidence IDs cited by this approval package.")
    blocked = [
        {"action_id": action["action_id"], "missing_evidence_ids": sorted(excluded.intersection(action["evidence_ids"]))}
        for action in package["actions"] if excluded.intersection(action["evidence_ids"])
    ]
    return {
        "schema_version": "round2.challenge.v1",
        "run_id": package["run_id"],
        "package_sha256": package["package_sha256"],
        "excluded_evidence_ids": sorted(excluded),
        "blocked_actions": blocked,
        "remaining_action_ids": [
            action["action_id"] for action in package["actions"]
            if not excluded.intersection(action["evidence_ids"])
        ],
        "stored_package_changed": False,
        "interpretation": "Counterfactual evidence sufficiency only; this does not rerun the investigator or assert a new root cause.",
    }
