"""Durable investigation and decision storage for hosted deployments."""

from __future__ import annotations

import tempfile
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from .approval import build_approval_package
from .store import RunStore


class PostgresRunStore(RunStore):
    def __init__(self, database_url: str) -> None:
        if not database_url:
            raise ValueError("DATABASE_URL is required for PostgreSQL run storage.")
        self.database_url = database_url

    def _connect(self):
        return psycopg.connect(self.database_url, connect_timeout=10)

    def check(self) -> None:
        with self._connect() as connection:
            connection.execute("SELECT 1 FROM investigation_runs LIMIT 1")

    def run_directory(self, run_id: str) -> Path:
        # The ledger is scratch space during an investigation. The complete result
        # is committed to PostgreSQL before it is returned to the caller.
        self._normalize_run_id(run_id)
        return Path(tempfile.mkdtemp(prefix="causalpin-ledger-"))

    def save(self, run_id: str, detail: dict[str, Any]) -> dict[str, Any]:
        safe_run_id = self._normalize_run_id(run_id)
        persisted = {
            **detail,
            "run_id": safe_run_id,
            "created_at": detail.get("created_at") or datetime.now(timezone.utc).isoformat(),
        }
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO investigation_runs (run_id, detail) VALUES (%s, %s)",
                (safe_run_id, Jsonb(json.loads(json.dumps(persisted, default=str)))),
            )
        return persisted

    def get(self, run_id: str) -> dict[str, Any] | None:
        try:
            safe_run_id = self._normalize_run_id(run_id)
        except ValueError:
            return None
        with self._connect() as connection:
            row = connection.execute(
                "SELECT detail FROM investigation_runs WHERE run_id = %s", (safe_run_id,)
            ).fetchone()
        return row[0] if row else None

    def list(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT r.detail, d.decision FROM investigation_runs r
                   LEFT JOIN investigation_decisions d ON d.run_id = r.run_id
                   ORDER BY r.created_at DESC LIMIT 500"""
            ).fetchall()
        items = []
        for detail, decision in rows:
            items.append({
                "run_id": detail["run_id"],
                "status": detail["status"],
                "service": detail.get("service", "unknown"),
                "title": detail.get("summary", "Incident investigation"),
                "created_at": detail["created_at"],
                "confidence": detail.get("confidence", 0.0),
                "signature_valid": detail.get("signature_valid", False),
                "approval_status": decision["status"] if decision else detail.get("approval_package", {}).get("approval", {}).get("status", "NOT_AVAILABLE"),
                "mode": (detail.get("usage") or {}).get("exact_mode"),
                "data_origin": (detail.get("incident") or {}).get("data_origin"),
            })
        return items

    def get_approval(self, run_id: str) -> dict[str, Any] | None:
        try:
            safe_run_id = self._normalize_run_id(run_id)
        except ValueError:
            return None
        with self._connect() as connection:
            row = connection.execute(
                """SELECT r.detail, d.decision FROM investigation_runs r
                   LEFT JOIN investigation_decisions d ON d.run_id = r.run_id
                   WHERE r.run_id = %s""",
                (safe_run_id,),
            ).fetchone()
        if row is None:
            return None
        detail, decision = row
        package = detail.get("approval_package") or build_approval_package(detail)
        return {**package, "approval": {"status": decision["status"], "decision": decision}} if decision else package

    def decide_approval(
        self, run_id: str, choice: str, actor_id: str, actor_name: str, actor_role: str, comment: str
    ) -> dict[str, Any]:
        if choice not in {"approve", "reject", "request_more_investigation"}:
            raise ValueError("Invalid approval decision.")
        if actor_role not in {"commander", "qa_reviewer"} or not actor_id or not actor_name:
            raise PermissionError("An authorized reviewer is required.")
        safe_run_id = self._normalize_run_id(run_id)
        with self._connect() as connection:
            row = connection.execute(
                "SELECT detail FROM investigation_runs WHERE run_id = %s FOR UPDATE", (safe_run_id,)
            ).fetchone()
            if row is None:
                raise FileNotFoundError("Investigation not found.")
            package = row[0].get("approval_package") or build_approval_package(row[0])
            existing = connection.execute(
                "SELECT 1 FROM investigation_decisions WHERE run_id = %s", (safe_run_id,)
            ).fetchone()
            if existing or package["approval"]["status"] != "AWAITING_REVIEW":
                raise RuntimeError("This package is not awaiting a decision.")
            decision = {
                "choice": choice,
                "status": {
                    "approve": "APPROVED_NOT_APPLIED",
                    "reject": "REJECTED",
                    "request_more_investigation": "MORE_INVESTIGATION_REQUESTED",
                }[choice],
                "actor_id": actor_id,
                "actor_name": actor_name,
                "actor_role": actor_role,
                "comment": comment.strip(),
                "decided_at": datetime.now(timezone.utc).isoformat(),
                "package_sha256": package["package_sha256"],
            }
            connection.execute(
                "INSERT INTO investigation_decisions (run_id, decision) VALUES (%s, %s)",
                (safe_run_id, Jsonb(decision)),
            )
        return self.get_approval(safe_run_id)
