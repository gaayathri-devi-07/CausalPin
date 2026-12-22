from __future__ import annotations

import json
from pathlib import Path

from .gateway_client import MockGatewayClient
from .coordinator import run_investigation
from .scenario_logic import SCENARIOS


def export_usage() -> tuple[Path, Path]:
    runs = []
    for index in range(1, 9):
        gateway = MockGatewayClient()
        result = run_investigation(dict(SCENARIOS[str(index)]), gateway=gateway, mode="replay")
        runs.append(result["usage_manifest"])

    declaration = {
        "runs": runs,
        "estimation_note": "estimated (replay mode)",
        "totals": {
            "tokens_in": sum(item["tokens_in"] for item in runs),
            "tokens_out": sum(item["tokens_out"] for item in runs),
            "tool_calls": sum(item["tool_calls"] for item in runs),
            "tokens_saved_by_triage": sum(item["tokens_saved_by_triage"] for item in runs),
            "estimated_cost_usd": sum(item["estimated_cost_usd"] for item in runs),
        },
        "external_services": ["None in replay mode"],
    }
    root = Path(__file__).resolve().parent.parent
    json_path = root / "member1_usage_declaration.json"
    md_path = root / "member1_usage_declaration.md"
    json_path.write_text(json.dumps(declaration, indent=2, sort_keys=True), encoding="utf-8")
    md_lines = [
        "# Member 1 Usage Declaration",
        "",
        "- Token and cost figures: estimated (replay mode)",
        f"- Tokens in: {declaration['totals']['tokens_in']}",
        f"- Tokens out: {declaration['totals']['tokens_out']}",
        f"- Tool calls: {declaration['totals']['tool_calls']}",
        f"- Tokens saved by triage: {declaration['totals']['tokens_saved_by_triage']}",
        f"- Estimated cost USD: {declaration['totals']['estimated_cost_usd']:.8f}",
        "- External services: None in replay mode",
    ]
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(json_path)
    print(md_path)
    return json_path, md_path


if __name__ == "__main__":
    export_usage()
