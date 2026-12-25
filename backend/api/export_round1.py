"""Generate submission evidence from real offline investigations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.investigation.scenario_logic import SCENARIOS

from .app import _run
from .diagnosis import build_diagnosis, render_markdown


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Round 1 practice investigations")
    parser.add_argument("--output", type=Path, default=Path("submission/round1/generated"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = []
    for scenario_id in map(str, range(1, 9)):
        signal = dict(SCENARIOS[scenario_id])
        detail = _run(signal, "replay", practice_fixture=True)
        diagnosis = build_diagnosis(detail)
        stem = f"scenario-{scenario_id}"
        (args.output / f"{stem}-input.json").write_text(
            json.dumps(signal, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (args.output / f"{stem}-diagnosis.json").write_text(
            json.dumps(diagnosis, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
        )
        (args.output / f"{stem}-diagnosis.md").write_text(
            render_markdown(diagnosis), encoding="utf-8"
        )
        (args.output / f"{stem}-trace.jsonl").write_text(
            "".join(json.dumps(event, ensure_ascii=False, default=str) + "\n" for event in detail["reasoning_trace"]),
            encoding="utf-8",
        )
        summary.append({
            "scenario": scenario_id,
            "run_id": detail["run_id"],
            "status": detail["status"],
            "confidence": detail["confidence"],
            "evidence_records": len(detail["evidence"]),
            "verified_causes": len(diagnosis["diagnosis"]["root_causes"]),
            "tool_calls": detail["usage"].get("tool_calls", 0),
            "model_calls": detail["usage"].get("external_model_calls", 0),
        })
    (args.output / "results.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
