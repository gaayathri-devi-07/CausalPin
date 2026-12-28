"""Check a running CausalPin deployment through its public HTTP interface.

Use --exercise to create a throwaway explorer and a signed practice run.
"""

from __future__ import annotations

import argparse
import json
import secrets
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import HTTPCookieProcessor, Request, build_opener


class Client:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))

    def request(self, path: str, payload: dict | None = None) -> tuple[int, dict]:
        url = urljoin(self.base_url, path.lstrip("/"))
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            url,
            data=body,
            headers={
                "Accept": "application/json",
                "Origin": self.base_url.rstrip("/"),
                **({"Content-Type": "application/json"} if body is not None else {}),
            },
            method="POST" if body is not None else "GET",
        )
        try:
            response = self.opener.open(request, timeout=90)
        except HTTPError as error:
            response = error
        with response:
            try:
                result = json.load(response)
            except (json.JSONDecodeError, UnicodeDecodeError):
                result = {}
            return response.status, result


def check(status: int, expected: int, label: str) -> None:
    if status != expected:
        raise SystemExit(f"{label}: expected HTTP {expected}, received {status}")
    print(f"PASS {label}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", help="Application origin, for example https://causalpin.example.com")
    parser.add_argument("--exercise", action="store_true", help="Create a throwaway account and practice run")
    parser.add_argument("--judge", action="store_true", help="Exercise one-click judge entry")
    args = parser.parse_args()
    if not args.base_url.startswith(("https://", "http://localhost:", "http://127.0.0.1:")):
        parser.error("Use HTTPS for a public deployment.")

    client = Client(args.base_url)
    status, health = client.request("/api/backend/health")
    check(status, 200, "backend health")
    if health.get("status") != "healthy":
        raise SystemExit("backend health: response is not healthy")
    status, signup = client.request("/api/auth/signup")
    check(status, 200, "signup capability")
    status, judge = client.request("/api/auth/judge")
    check(status, 200, "judge capability")
    print(f"Signup available: {bool(signup.get('available'))}")
    print(f"Judge entry available: {bool(judge.get('available'))}")

    if args.exercise:
        if not signup.get("available"):
            raise SystemExit("Signup is unavailable on this deployment.")
        email = f"smoke-{secrets.token_hex(8)}@example.invalid"
        status, result = client.request(
            "/api/auth/signup",
            {"name": "Deployment Check", "email": email, "password": secrets.token_urlsafe(24)},
        )
        check(status, 201, "explorer signup")
        if result.get("user", {}).get("role") != "explorer":
            raise SystemExit("signup: unexpected role")
        status, _ = client.request("/api/backend/api/v1/scenarios/1/run", {"mode": "observed"})
        check(status, 403, "live-mode boundary")
        status, run = client.request("/api/backend/api/v1/scenarios/1/run", {"mode": "replay"})
        check(status, 200, "practice replay")
        run_id = run.get("run_id")
        if not run_id:
            raise SystemExit("practice replay: missing run ID")
        status, detail = client.request(f"/api/backend/api/v1/investigations/{run_id}")
        check(status, 200, "practice detail")
        if not detail.get("signature_valid"):
            raise SystemExit("practice detail: report signature is invalid")
        status, signature = client.request(
            f"/api/backend/api/v1/investigations/{run_id}/verify-signature", {}
        )
        check(status, 200, "persisted signature verification")
        if not signature.get("signature_valid"):
            raise SystemExit("persisted signature verification failed")
        status, history = client.request("/api/backend/api/v1/investigations")
        check(status, 200, "scoped history")
        if {item.get("run_id") for item in history.get("items", [])} != {run_id}:
            raise SystemExit("scoped history: another account's case is visible")
        other = Client(args.base_url)
        status, _ = other.request(
            "/api/auth/signup",
            {"name": "Other Deployment Check", "email": f"smoke-{secrets.token_hex(8)}@example.invalid", "password": secrets.token_urlsafe(24)},
        )
        check(status, 201, "second explorer signup")
        status, _ = other.request(f"/api/backend/api/v1/investigations/{run_id}")
        check(status, 404, "cross-account case isolation")
        status, other_history = other.request("/api/backend/api/v1/investigations")
        check(status, 200, "second account history")
        if other_history.get("items"):
            raise SystemExit("account isolation: another account's case is visible")

    if args.judge:
        if not judge.get("available"):
            raise SystemExit("Judge entry is unavailable on this deployment.")
        judge_client = Client(args.base_url)
        status, account = judge_client.request("/api/auth/judge", {})
        check(status, 200, "judge entry")
        if account.get("user", {}).get("role") != "explorer":
            raise SystemExit("judge entry: unexpected role")
        status, history = judge_client.request("/api/backend/api/v1/investigations")
        check(status, 200, "judge history")
        if not history.get("items"):
            raise SystemExit("judge entry: no prepared practice case")


if __name__ == "__main__":
    main()
