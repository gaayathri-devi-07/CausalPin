from __future__ import annotations

import argparse
import json
from backend.paths import data_dir

from .coordinator import run_investigation
from .gateway_client import BundleEvidenceGateway, MockGatewayClient, TrustGuardGatewayAdapter
from .ingest import ingest_from_uploaded_files
from .scenario_logic import SCENARIOS


def main() -> None:
    parser = argparse.ArgumentParser(description="CausalPin incident investigation CLI")
    parser.add_argument("--scenario", default="all", help="1..8, all, or helper fixture name")
    parser.add_argument("--input", action="append", default=[], help="Uploaded signal file")
    parser.add_argument("--mode", choices=["replay", "live", "ollama"], default="replay")
    parser.add_argument("--gateway", choices=["mock", "trustguard"], default="mock")
    args = parser.parse_args()
    if args.mode != "replay" and args.gateway != "trustguard":
        parser.error("Live and Ollama modes require --gateway trustguard for live evidence retrieval.")

    inputs: list[dict]
    if args.input:
        inputs = ingest_from_uploaded_files(args.input)
    elif args.scenario == "all":
        inputs = [dict(SCENARIOS[str(index)]) for index in range(1, 9)]
    elif args.scenario in SCENARIOS:
        inputs = [dict(SCENARIOS[args.scenario])]
    else:
        parser.error("Unknown scenario")

    trace_dir = data_dir() / "reasoning_traces"
    trace_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, raw in enumerate(inputs, start=1):
        source = BundleEvidenceGateway(raw.get("evidence")) if args.input and args.mode == "replay" else MockGatewayClient()
        gateway = (
            source
            if args.gateway == "mock"
            else TrustGuardGatewayAdapter(
                member2_gateway=source if args.mode == "replay" else None,
                incident_id=f"cli-{args.scenario}-{index}",
                evidence_mode="replay" if args.mode == "replay" else "live",
            )
        )
        result = run_investigation(raw, gateway=gateway, mode=args.mode)
        trace_path = trace_dir / f"scenario-{args.scenario}-{index}.jsonl"
        with trace_path.open("w", encoding="utf-8") as stream:
            for event in result["reasoning_trace"]:
                stream.write(json.dumps(event, sort_keys=True) + "\n")
        row = {
            "scenario": str(raw.get("scenario", index)),
            "verdict": result["verdict"],
            "domains": ",".join(result["domains"]) or "-",
            "secondary_fault": result["secondary_fault"],
            "llm_tokens": (
                None
                if result["usage_manifest"]["tokens_in"] is None
                or result["usage_manifest"]["tokens_out"] is None
                else result["usage_manifest"]["tokens_in"] + result["usage_manifest"]["tokens_out"]
            ),
            "tokens_saved": result["usage_manifest"]["tokens_saved_by_triage"],
            "trace": str(trace_path),
        }
        rows.append(row)
        print(json.dumps(result, sort_keys=True))

    print("Scenario | Verdict | Domains | Secondary | LLM Tokens | Tokens Saved | Trace")
    for row in rows:
        print(
            f"{row['scenario']} | {row['verdict']} | {row['domains']} | "
            f"{row['secondary_fault']} | {row['llm_tokens'] if row['llm_tokens'] is not None else 'unknown'} | "
            f"{row['tokens_saved']} | {row['trace']}"
        )


if __name__ == "__main__":
    main()
