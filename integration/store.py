from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID


class RunStore:
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root else Path(__file__).resolve().parents[1] / ".runtime_data"
        self.root.mkdir(parents=True, exist_ok=True)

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
            detail = self.get(path.name)
            if detail is not None:
                items.append({
                    "run_id": detail["run_id"],
                    "status": detail["status"],
                    "service": detail.get("service", "unknown"),
                    "title": detail.get("summary", "Incident investigation"),
                    "created_at": detail["created_at"],
                    "confidence": detail.get("confidence", 0.0),
                    "signature_valid": detail.get("signature_valid", False),
                })
        return sorted(items, key=lambda item: item["created_at"], reverse=True)

