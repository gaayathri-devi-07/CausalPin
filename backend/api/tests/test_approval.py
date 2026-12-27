from __future__ import annotations

from uuid import uuid4

import pytest

from backend.api.approval import build_approval_package, challenge_approval_package, render_approval_markdown
from backend.api.store import RunStore


def sample_detail() -> dict:
    run_id = str(uuid4())
    evidence_id = str(uuid4())
    return {
        "run_id": run_id,
        "status": "DIAGNOSED",
        "service": "billing-api",
        "summary": "Billing API errors increased after a dependency change",
        "incident": {"service": "billing-api", "repository": "reported/repo"},
        "confidence": 0.82,
        "report_sha256": "a" * 64,
        "evidence": [{"evidence_id": evidence_id}],
        "root_causes": [{
            "claim_id": "verified-claim",
            "failure_class": "api_failure",
            "from_node": "dependency rate limit",
            "to_node": "billing API errors",
            "hypothesis": "Dependency rate limiting preceded API errors",
            "evidence_ids": [evidence_id],
        }],
        "missing_evidence_cards": [],
    }


def test_package_references_only_retrieved_evidence_and_never_applies_change():
    detail = sample_detail()
    package = build_approval_package(detail)
    assert package["schema_version"] == "round2.v1"
    assert package["recommendation_status"] == "READY_FOR_REVIEW"
    assert package["actions"][0]["evidence_ids"] == [detail["evidence"][0]["evidence_id"]]
    assert package["actions"][0]["execution_status"] == "NOT_APPLIED"
    assert package["actions"][0]["reported_location"] == "reported/repo"
    assert package["actions"][0]["location_verified"] is False
    assert "not applied" in render_approval_markdown(package).lower()


def test_inconclusive_or_uncited_diagnosis_has_no_action():
    detail = sample_detail()
    detail["status"] = "INCONCLUSIVE"
    assert build_approval_package(detail)["actions"] == []
    detail["status"] = "DIAGNOSED"
    detail["root_causes"][0]["evidence_ids"] = ["fabricated"]
    assert build_approval_package(detail)["actions"] == []


def test_source_reported_configuration_is_specific_but_not_claimed_as_verified():
    detail = sample_detail()
    detail["incident"].pop("repository")
    detail["evidence"][0]["content"] = (
        '{"config_ref":"public.sandbox_config.amount_column",'
        '"selected_column":"missing_total_cents",'
        '"source_table":"public.sandbox_orders"}'
    )
    action = build_approval_package(detail)["actions"][0]
    assert "missing_total_cents" in action["proposed_change"]
    assert action["reported_location"] == "public.sandbox_config.amount_column"
    assert action["location_verified"] is False


def test_human_decision_is_terminal_and_audited(tmp_path):
    store = RunStore(tmp_path)
    detail = sample_detail()
    detail["approval_package"] = build_approval_package(detail)
    store.save(detail["run_id"], detail)
    with pytest.raises(PermissionError):
        store.decide_approval(detail["run_id"], "approve", "id", "Auditor", "auditor", "")
    package = store.decide_approval(detail["run_id"], "approve", "id", "Reviewer", "qa_reviewer", "Reviewed evidence")
    assert package["approval"]["status"] == "APPROVED_NOT_APPLIED"
    assert package["approval"]["decision"]["package_sha256"] == detail["approval_package"]["package_sha256"]
    with pytest.raises(RuntimeError):
        store.decide_approval(detail["run_id"], "reject", "id", "Reviewer", "qa_reviewer", "")
    assert store.get_approval(detail["run_id"])["approval"]["status"] == "APPROVED_NOT_APPLIED"


def test_evidence_challenge_is_read_only_and_blocks_unsupported_action():
    package = build_approval_package(sample_detail())
    evidence_id = package["actions"][0]["evidence_ids"][0]
    challenge = challenge_approval_package(package, [evidence_id])
    assert challenge["blocked_actions"][0]["action_id"] == package["actions"][0]["action_id"]
    assert challenge["remaining_action_ids"] == []
    assert challenge["stored_package_changed"] is False
    assert package["approval"]["status"] == "AWAITING_REVIEW"
    with pytest.raises(ValueError):
        challenge_approval_package(package, ["not-retrieved"])


def test_list_reports_mode_without_fetching_each_run_from_browser(tmp_path):
    store = RunStore(tmp_path)
    detail = sample_detail()
    detail["created_at"] = "2026-12-27T00:00:00+00:00"
    detail["usage"] = {"exact_mode": "observed"}
    store.save(detail["run_id"], detail)
    assert store.list()[0]["mode"] == "observed"
