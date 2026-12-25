from __future__ import annotations

import argparse
import json
import os
import time
from typing import Any

from .coordinator import run_investigation
from .gateway_client import MockGatewayClient


WORKLOAD = {
    "scenario": "controlled_benchmark",
    "service": "benchmark",
    "metric": "multi-domain",
    "symptom": (
        "Database connection failover, GCP region quota, expired IAM token, API 429, "
        "SQL query join change, schema contract change, currency semantic drift, "
        "inventory pipeline data quality, application code defect"
    ),
}


class DelayedGateway(MockGatewayClient):
    def __init__(self, delay_seconds: float) -> None:
        super().__init__()
        self.delay_seconds = delay_seconds

    def fetch_evidence(self, tool_name: str, params: dict[str, Any]):
        time.sleep(self.delay_seconds)
        return super().fetch_evidence(tool_name, params)


def _measure(concurrency: int, delay_seconds: float) -> dict[str, Any]:
    previous = os.environ.get("SPECIALIST_MAX_CONCURRENCY")
    os.environ["SPECIALIST_MAX_CONCURRENCY"] = str(concurrency)
    gateway = DelayedGateway(delay_seconds)
    started = time.perf_counter()
    try:
        result = run_investigation(dict(WORKLOAD), gateway=gateway, mode="replay")
    finally:
        if previous is None:
            os.environ.pop("SPECIALIST_MAX_CONCURRENCY", None)
        else:
            os.environ["SPECIALIST_MAX_CONCURRENCY"] = previous
    total_ms = (time.perf_counter() - started) * 1000
    latencies = {
        finding["specialist_id"]: finding["execution_latency_ms"]
        for finding in result["specialist_findings"]
    }
    work_ms = sum(latencies.values()) if concurrency == 1 else max(latencies.values(), default=0)
    return {
        "configured_concurrency": concurrency,
        "agent_latencies_ms": latencies,
        "total_latency_ms": round(total_ms, 2),
        "max_concurrent_agents": result["usage_manifest"]["max_concurrent_specialists"],
        "orchestration_overhead_ms": round(max(0.0, total_ms - work_ms), 2),
        "evidence_tool_calls": gateway.fetch_count,
        "scenario_verdict": result["verdict"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Measure specialist orchestration with identical delayed replay evidence."
    )
    parser.add_argument("--delay-ms", type=float, default=50.0)
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args()
    if args.delay_ms <= 0 or args.concurrency < 1:
        parser.error("--delay-ms and --concurrency must be positive")

    warmup_started = time.perf_counter()
    run_investigation(
        {"service": "benchmark", "metric": "warmup", "symptom": "Routine benchmark warm-up"},
        gateway=MockGatewayClient(),
        mode="replay",
    )
    warmup_ms = (time.perf_counter() - warmup_started) * 1000
    sequential = _measure(1, args.delay_ms / 1000)
    concurrent = _measure(args.concurrency, args.delay_ms / 1000)
    speedup = (
        sequential["total_latency_ms"] / concurrent["total_latency_ms"]
        if concurrent["total_latency_ms"]
        else None
    )
    print(json.dumps({
        "workload": "same nine-specialist replay signal and fixed per-evidence delay",
        "provider_calls": 0,
        "real_provider_latency_claimed": False,
        "runtime_warmup_ms_not_included_in_measurements": round(warmup_ms, 2),
        "sequential": sequential,
        "concurrent": concurrent,
        "speedup": round(speedup, 3) if speedup is not None else None,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
