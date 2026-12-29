from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from backend.paths import data_dir


class RunStore:
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root else data_dir()
        self.root.mkdir(parents=True, exist_ok=True)
        self._decision_lock = threading.Lock()

    def run_directory(self, run_id: str) -> Path:
        safe_run_id = self._normalize_run_id(run_id)
        path = self.root / safe_run_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    @staticmethod
    def _normalize_run_id(run_id: str) -> str:
        try:
            return str(UUID(run_id))
        except (TypeError, ValueError, AttributeError) as error:
            raise ValueError("Invalid run ID.") from error

    @staticmethod
    def _write_json(path: Path, payload: Any) -> None:
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, default=str),
            encoding="utf-8",
        )
        temporary.replace(path)

    def save(self, run_id: str, detail: dict[str, Any]) -> dict[str, Any]:
        directory = self.run_directory(run_id)
        persisted = {
            **detail,
            "run_id": run_id,
            "created_at": detail.get("created_at") or datetime.now(timezone.utc).isoformat(),
        }
        self._write_json(directory / "investigation.json", persisted)
        for key, filename in (
            ("evidence", "evidence.json"),
            ("reasoning_trace", "reasoning_trace.json"),
            ("usage", "usage.json"),
            ("domino_graph", "domino_graph.json"),
            ("report_bundle", "report_bundle.json"),
            ("security_audit", "security_audit.json"),
        ):
            self._write_json(directory / filename, persisted.get(key, [] if key in {"evidence", "reasoning_trace", "security_audit"} else {}))
        return persisted

    def get(self, run_id: str) -> dict[str, Any] | None:
        try:
            safe_run_id = self._normalize_run_id(run_id)
        except ValueError:
            return None
        path = self.root / safe_run_id / "investigation.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def list(self) -> list[dict[str, Any]]:
        items = []
        if not self.root.exists():
            return items
        for path in self.root.iterdir():
            if not path.is_dir():
                continue
            try:
                detail = self.get(path.name)
            except (OSError, json.JSONDecodeError):
                continue
            if detail is not None:
                approval_status = detail.get("approval_package", {}).get("approval", {}).get("status", "NOT_AVAILABLE")
                decision_path = path / "approval_decision.json"
                if decision_path.is_file():
                    try:
                        approval_status = json.loads(decision_path.read_text(encoding="utf-8"))["status"]
                    except (OSError, json.JSONDecodeError, KeyError):
                        approval_status = "DECISION_RECORD_UNAVAILABLE"
                items.append({
                    "run_id": detail["run_id"],
                    "status": detail["status"],
                    "service": detail.get("service", "unknown"),
                    "title": detail.get("summary", "Incident investigation"),
                    "created_at": detail["created_at"],
                    "confidence": detail.get("confidence", 0.0),
                    "signature_valid": detail.get("signature_valid", False),
                    "approval_status": approval_status,
                    "mode": (detail.get("usage") or {}).get("exact_mode"),
                    "data_origin": (detail.get("incident") or {}).get("data_origin"),
                })
        return sorted(items, key=lambda item: item["created_at"], reverse=True)

    def get_approval(self, run_id: str) -> dict[str, Any] | None:
        detail = self.get(run_id)
        if detail is None:
            return None
        from .approval import build_approval_package

        package = detail.get("approval_package") or build_approval_package(detail)
        decision_path = self.root / self._normalize_run_id(run_id) / "approval_decision.json"
        if decision_path.is_file():
            decision = json.loads(decision_path.read_text(encoding="utf-8"))
            package = {**package, "approval": {"status": decision["status"], "decision": decision}}
        return package

    def decide_approval(
        self, run_id: str, choice: str, actor_id: str, actor_name: str, actor_role: str, comment: str
    ) -> dict[str, Any]:
        if choice not in {"approve", "reject", "request_more_investigation"}:
            raise ValueError("Invalid approval decision.")
        if actor_role not in {"commander", "qa_reviewer"} or not actor_id or not actor_name:
            raise PermissionError("An authorized reviewer is required.")
        with self._decision_lock:
            package = self.get_approval(run_id)
            if package is None:
                raise FileNotFoundError("Investigation not found.")
            if package["approval"]["status"] != "AWAITING_REVIEW":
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
            path = self.root / self._normalize_run_id(run_id) / "approval_decision.json"
            try:
                with path.open("x", encoding="utf-8") as stream:
                    json.dump(decision, stream, ensure_ascii=False, sort_keys=True, indent=2)
                    stream.flush()
                    os.fsync(stream.fileno())
            except FileExistsError as error:
                raise RuntimeError("This package already has a decision.") from error
            return self.get_approval(run_id)

