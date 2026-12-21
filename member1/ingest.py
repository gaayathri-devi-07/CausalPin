from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .contracts import NormalizedSignal


def utc_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    try:
        if isinstance(value, datetime):
            parsed = value
        else:
            text = str(value).strip()
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def _first(mapping: dict[str, Any], *keys: str, default: Any = "") -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return default


def normalize_signal(raw_signal: dict[str, Any] | str) -> NormalizedSignal:
    if isinstance(raw_signal, str):
        try:
            data = json.loads(raw_signal)
        except json.JSONDecodeError:
            data = {"log_text": raw_signal}
    else:
        data = dict(raw_signal)

    labels = data.get("labels") if isinstance(data.get("labels"), dict) else {}
    annotations = data.get("annotations") if isinstance(data.get("annotations"), dict) else {}
    timestamp = utc_datetime(_first(data, "timestamp", "timestamp_utc", "startsAt", "time"))
    start = utc_datetime(_first(data, "window_start", "start", "startsAt"))
    end = utc_datetime(_first(data, "window_end", "end", "endsAt"))
    clock_gap = timestamp is None and start is None
    if timestamp is None:
        timestamp = start or end

    service = str(_first(data, "service", "service_name", "component", default=_first(labels, "service", "job", default="unknown")))
    metric = str(_first(data, "metric", "metric_name", "alertname", default=_first(labels, "alertname", "metric", default="unknown")))
    symptom = str(_first(data, "symptom", "message", "summary", "description", "log_text", default=_first(annotations, "summary", "description", default="")))
    symptoms = [item.strip() for item in data.get("symptoms", []) if isinstance(item, str)] if isinstance(data.get("symptoms"), list) else ([symptom] if symptom else [])
    raw_payload = raw_signal if isinstance(raw_signal, str) else json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)
    window = f"{start.isoformat() if start else ''}/{end.isoformat() if end else ''}"
    idempotency_key = hashlib.sha256(f"{service}|{metric}|{window}|{symptom}".encode("utf-8")).hexdigest()

    payload = dict(data)
    payload.update({
        "service": service,
        "metric": metric,
        "symptom": symptom,
        "symptoms": symptoms,
        "timestamp_utc": timestamp,
        "window_start": start,
        "window_end": end,
        "clock_gap": clock_gap,
        "idempotency_key": idempotency_key,
        "raw_payload": raw_payload,
    })
    return NormalizedSignal(**payload)


def ingest_from_uploaded_files(paths: list[str] | tuple[str, ...]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path_text in paths:
        path = Path(path_text)
        suffix = path.suffix.lower()
        text = path.read_text(encoding="utf-8", errors="replace")
        if suffix == ".jsonl":
            for line in text.splitlines():
                if line.strip():
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        records.append({"log_text": line})
        elif suffix == ".json":
            try:
                loaded = json.loads(text)
                records.extend(loaded if isinstance(loaded, list) else [loaded])
            except json.JSONDecodeError:
                records.append({"log_text": text})
        elif suffix == ".csv":
            records.extend(dict(row) for row in csv.DictReader(text.splitlines()))
        else:
            records.append({"log_text": text, "source_path": str(path)})
    return records
