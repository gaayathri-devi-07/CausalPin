"""Operate the demo data platform separately from the read-only investigator."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from urllib import request

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]


def call(base_url: str, token: str, path: str, method: str = "POST") -> dict:
    req = request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=b"{}" if method == "POST" else None,
        headers={"Content-Type": "application/json", "x-sandbox-operator-token": token},
        method=method,
    )
    with request.urlopen(req, timeout=240) as response:
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the independent order-platform incident demo")
    parser.add_argument("action", choices=["demo", "reset", "run", "fault", "status"], nargs="?", default="demo")
    parser.add_argument("--url", default="http://127.0.0.1:8010")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env", override=False)
    token = os.getenv("SANDBOX_OPERATOR_TOKEN", "")
    if len(token) < 32:
        parser.error("Set SANDBOX_OPERATOR_TOKEN (at least 32 characters) in .env")
    if args.action == "demo":
        for label, path in (
            ("Healthy baseline", "/reset"),
            ("Healthy pipeline run", "/pipeline/run"),
            ("Controlled fault", "/fault/missing-column"),
            ("Observed incident and automatic investigation", "/pipeline/run"),
        ):
            result = call(args.url, token, path)
            print(f"{label}: {json.dumps(result, indent=2)}")
        return
    paths = {"reset": "/reset", "run": "/pipeline/run", "fault": "/fault/missing-column", "status": "/status"}
    method = "GET" if args.action == "status" else "POST"
    print(json.dumps(call(args.url, token, paths[args.action], method), indent=2))


if __name__ == "__main__":
    main()
