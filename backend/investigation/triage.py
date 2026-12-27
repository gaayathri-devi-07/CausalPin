from __future__ import annotations

import math
import re
from typing import Any

from sqlglot import parse_one

from .contracts import (
    Domain,
    FailureClass,
    MissingEvidenceHint,
    NormalizedSignal,
    TriageResult,
)


NAIVE_FULL_LOG_TOKENS = 3200


def _text(signal: NormalizedSignal) -> str:
    extra = signal.model_dump(include={"log_text", "message", "summary", "description", "symptom"})
    return " ".join(str(value) for value in extra.values() if value).lower()


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def _mad(values: list[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    center = _median(values)
    deviation = [_median([abs(value - center) for value in values])]
    return center, deviation[0] * 1.4826


def _numbers(values: Any) -> list[float]:
    if isinstance(values, dict):
        values = values.values()
    if not isinstance(values, (list, tuple)):
        return []
    return [float(value) for value in values if isinstance(value, (int, float))]


def sql_semantic_diff(sql_before: str, sql_after: str) -> list[str]:
    findings: list[str] = []
    if not sql_before or not sql_after:
        return findings
    try:
        before = parse_one(sql_before, dialect="postgres")
        after = parse_one(sql_after, dialect="postgres")
    except Exception as exc:
        return [f"SQL parse could not be completed: {type(exc).__name__}"]

    before_sql = before.sql(dialect="postgres")
    after_sql = after.sql(dialect="postgres")
    if before_sql == after_sql:
        return findings

    before_tokens = set(re.findall(r"\b(?:usd|inr|eur|utc|ist)\b", before_sql, re.I))
    after_tokens = set(re.findall(r"\b(?:usd|inr|eur|utc|ist)\b", after_sql, re.I))
    if before_tokens != after_tokens:
        findings.append("Currency or timezone literals changed")

    before_where = before.find_all(relation_name for relation_name in ()) if False else list(before.find_all(type(before.args.get("where")))) if False else []
    if str(before.args.get("where")) != str(after.args.get("where")):
        if "where" not in before_sql.lower() and "where" in after_sql.lower():
            findings.append("WHERE clause changed")
        elif "where" in before_sql.lower() and "where" not in after_sql.lower():
            findings.append("WHERE clause was dropped")
        else:
            findings.append("WHERE predicate changed")

    if before.args.get("joins") and after.args.get("joins"):
        before_join_keys = sorted(str(join.args.get("on")) for join in before.args["joins"])
        after_join_keys = sorted(str(join.args.get("on")) for join in after.args["joins"])
        if before_join_keys != after_join_keys:
            findings.append("JOIN deduplication or join keys changed")

    for node_name in ("Group", "Sum", "Count", "Avg", "Max", "Min"):
        before_count = len(list(before.find_all(getattr(__import__("sqlglot").expressions, node_name))))
        after_count = len(list(after.find_all(getattr(__import__("sqlglot").expressions, node_name))))
        if before_count != after_count:
            findings.append("Aggregation function changed")
            break
    return findings


def run_deterministic_triage(signal: NormalizedSignal) -> TriageResult:
    text = _text(signal)
    flagged: dict[Domain, int] = {domain: 0 for domain in Domain}
    failures: list[FailureClass] = []
    hints: list[MissingEvidenceHint] = []
    ruled_out: list[Any] = []
    unrecorded: list[str] = []

    extra = signal.model_dump()
    baseline = _numbers(extra.get("baseline") or extra.get("baseline_values"))
    current = _numbers(extra.get("current") or extra.get("current_values"))
    recovered = bool(extra.get("recovered", False))
    if baseline and current:
        center, mad = _mad(baseline)
        z_score = max((abs(value - center) / mad if mad else 0.0) for value in current)
        if z_score >= 3.5:
            flagged[Domain.DATABASE] += 2
            failures.append(FailureClass.SQL_TRANSFORMATION_ERROR)
        if recovered and z_score >= 3.5 and not any(item in text for item in ("cascade", "downstream", "500", "timeout", "crash")):
            return TriageResult(
                is_false_alarm=True,
                tokens_saved_by_triage=NAIVE_FULL_LOG_TOKENS,
                flagged_domains=[],
            )

    if any(code in text for code in ("429", "rate limit", "5xx", "500", "502", "503", "504", "latency")):
        flagged[Domain.BACKEND] += 3
        failures.append(FailureClass.API_FAILURE)

    columns_before = extra.get("columns_before") or []
    columns_after = extra.get("columns_after") or []
    if isinstance(columns_before, list) and isinstance(columns_after, list):
        changed = set(columns_before) ^ set(columns_after)
        before_types = extra.get("column_types_before") or {}
        after_types = extra.get("column_types_after") or {}
        changed |= {column for column in set(before_types) & set(after_types) if before_types[column] != after_types[column]}
        if changed:
            flagged[Domain.DATABASE] += 4
            failures.append(FailureClass.SCHEMA_CONTRACT_CHANGE)

    sql_before = str(extra.get("sql_before") or "")
    sql_after = str(extra.get("sql_after") or "")
    semantic_findings = sql_semantic_diff(sql_before, sql_after)
    if semantic_findings:
        flagged[Domain.DATABASE] += 5
        failures.append(FailureClass.SEMANTIC_DRIFT)

    if any(term in text for term in (
        "expired", "unauthorized", "forbidden", "permission denied", "iam", "token",
        "401", "403", "prompt injection", "ignore previous instructions", "untrusted instruction",
    )):
        flagged[Domain.SECURITY] += 4
        failures.append(FailureClass.AUTH_PERMISSION_CONNECTIVITY)

    if any(term in text for term in ("missing logs", "no telemetry", "network unavailable", "silent window")):
        hints.append(MissingEvidenceHint(hint="Telemetry or network evidence is unavailable", needed_evidence="network, logs, or metrics window"))

    if any(term in text for term in ("deploy", "commit", "config", "console")) and any(term in text for term in ("unrecorded", "unknown change", "no matching")):
        unrecorded.append("Metric/config discontinuity has no matching deployment or Git commit")
        flagged[Domain.INFRASTRUCTURE] += 3
        failures.append(FailureClass.UNRECORDED_CONSOLE_EDIT)

    if any(term in text for term in ("coldchain", "cold chain", "reefer", "vaccine", "excursion", "temperature")):
        flagged[Domain.INFRASTRUCTURE] += 4
        flagged[Domain.DATABASE] += 2

    if any(term in text for term in ("pipeline", "data warehouse", "inventory", "connection", "crash", "gcp")):
        flagged[Domain.DATABASE] += 1
        flagged[Domain.INFRASTRUCTURE] += 2

    if any(term in f"{signal.metric} {text}" for term in ("freshness", "pipeline", "rollup", "aggregation", "ingestion")):
        flagged[Domain.INFRASTRUCTURE] += 2
        flagged[Domain.DATABASE] += 1
        failures.append(FailureClass.DATA_PIPELINE_FAILURE)

    ranked = [domain for domain, _ in sorted(flagged.items(), key=lambda item: (-item[1], item[0].value)) if flagged[domain] > 0][:3]
    if not ranked:
        ranked = [Domain.BACKEND]
    return TriageResult(
        flagged_domains=ranked,
        failure_classes=list(dict.fromkeys(failures)),
        missing_evidence_hints=hints,
        unrecorded_changes=unrecorded,
        tokens_saved_by_triage=max(0, NAIVE_FULL_LOG_TOKENS - 100),
    )
