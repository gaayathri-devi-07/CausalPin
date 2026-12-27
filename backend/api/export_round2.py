"""Regenerate the reproducible Round 2 approval packages and traces."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.investigation.scenario_logic import SCENARIOS

from .app import _run
from .approval import render_approval_markdown


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Round 2 practice approval packages")
    parser.add_argument("--output", type=Path, default=Path("submission/round2/generated"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = []
    for scenario_id in map(str, range(1, 9)):
        signal = dict(SCENARIOS[scenario_id])
        detail = _run(signal, "replay", practice_fixture=True)
        package = detail["approval_package"]
        stem = f"scenario-{scenario_id}"
        (args.output / f"{stem}-approval.json").write_text(
            json.dumps(package, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
        )
        (args.output / f"{stem}-approval.md").write_text(render_approval_markdown(package), encoding="utf-8")
        (args.output / f"{stem}-trace.jsonl").write_text(
            "".join(json.dumps(item, ensure_ascii=False, default=str) + "\n" for item in detail["reasoning_trace"]),
            encoding="utf-8",
        )
        summary.append({
            "scenario": scenario_id,
            "run_id": detail["run_id"],
            "status": detail["status"],
            "recommendation_status": package["recommendation_status"],
            "approval_status": package["approval"]["status"],
            "actions": len(package["actions"]),
            "evidence_records": len(detail["evidence"]),
            "external_model_calls": detail["usage"].get("external_model_calls", 0),
        })
    (args.output / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
