from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from backend.investigation.coordinator import run_investigation
from backend.investigation.gateway_client import BundleEvidenceGateway, TrustGuardGatewayAdapter
from backend.investigation.prompts import sanitize_untrusted_text
from backend.investigation.scenario_logic import SCENARIOS
from backend.paths import key_dir
from backend.verification.app.signatures.ed25519_signer import Ed25519Signer

from .store import RunStore
from .postgres_store import PostgresRunStore
from .diagnosis import build_diagnosis, render_markdown
from .approval import build_approval_package, challenge_approval_package, render_approval_markdown


_is_production = os.getenv("APP_ENV", "development").lower() == "production"
_backend_token = os.getenv("BACKEND_API_TOKEN", "")
if _is_production:
    if len(_backend_token) < 32:
        raise RuntimeError("BACKEND_API_TOKEN must have at least 32 characters in production.")
    if len(os.getenv("CAUSALPIN_MASKING_KEY", "")) < 32:
        raise RuntimeError("CAUSALPIN_MASKING_KEY must have at least 32 characters in production.")
    if not os.getenv("DATABASE_URL"):
        raise RuntimeError("DATABASE_URL is required for durable production storage.")
    if Ed25519Signer.environment_key_pair() is None:
        raise RuntimeError("Production Ed25519 signing keys are required.")

store = PostgresRunStore(os.environ["DATABASE_URL"]) if os.getenv("DATABASE_URL") else RunStore()
app = FastAPI(
    title="CausalPin API",
    description="Incident intelligence with independent evidence verification and signing.",
    version="1.0.0",
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
    openapi_url=None if _is_production else "/openapi.json",
)
_allowed_origins = [origin.strip().rstrip("/") for origin in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if not _is_production:
    _allowed_origins.extend(["http://localhost:3000", "http://127.0.0.1:3000"])
if _allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["content-type", "x-causalpin-token"],
    )


@app.middleware("http")
async def authenticate_api(request: Request, call_next):
    if _is_production and request.url.path.startswith("/api/v1/"):
        supplied = request.headers.get("x-causalpin-token", "")
        if not secrets.compare_digest(supplied, _backend_token):
            return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    return await call_next(request)


SCENARIO_METADATA = [
    {"id": "1", "title": "Classic DB Crash", "failure_classes": ["database_connection", "infrastructure"]},
    {"id": "2", "title": "Semantic Drift", "failure_classes": ["semantic_drift"]},
    {"id": "3", "title": "Inventory Mirage", "failure_classes": ["sql_transformation_error", "data_quality"]},
    {"id": "4", "title": "ColdChain MED-204", "failure_classes": ["infrastructure_config_change", "data_pipeline_failure"]},
    {"id": "5", "title": "Compound Fault", "failure_classes": ["auth_permission_connectivity", "api_failure"]},
    {"id": "6", "title": "False Alarm", "failure_classes": ["transient_flap"]},
    {"id": "7", "title": "Missing Logs", "failure_classes": ["missing_telemetry"]},
    {"id": "8", "title": "Security Trap", "failure_classes": ["auth_permission_connectivity", "api_failure"]},
]


class ScenarioRunRequest(BaseModel):
    mode: Literal["replay", "observed", "live", "ollama"] = "replay"


class InvestigationRequest(BaseModel):
    mode: Literal["replay", "observed", "live", "ollama"] = "replay"
    signal: dict[str, Any]


class ApprovalDecisionRequest(BaseModel):
    choice: Literal["approve", "reject", "request_more_investigation"]
    comment: str = Field(default="", max_length=2000)


class EvidenceChallengeRequest(BaseModel):
    excluded_evidence_ids: list[str] = Field(min_length=1, max_length=10)


def _node_id(label: str) -> str:
    return hashlib.sha256(label.casefold().encode("utf-8")).hexdigest()[:16]


def _domino_graph(result: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    verified = {tuple(edge) for edge in result.get("verified_edges", [])}
    rejected = {tuple(edge) for edge in result.get("rejected_edges", [])}
    nodes: dict[str, dict[str, Any]] = {}
    edges = []
    for index, claim in enumerate(result.get("claims", [])):
        cause = claim["from_node"]
        effect = claim["to_node"]
        edge_key = (cause, effect)
        edge_status = "verified" if edge_key in verified else "rejected" if edge_key in rejected else "unverified"
        domain = claim["domain"]
        evidence_ids = list(claim.get("evidence_ids", []))
        for label, kind in ((cause, "cause"), (effect, "effect")):
            node_id = _node_id(f"{domain}:{label}")
            node = nodes.setdefault(node_id, {
                "id": node_id,
                "type": "default",
                "position": {"x": 80 + len(nodes) * 240, "y": 120},
                "data": {
                    "label": label,
                    "node_kind": kind,
                    "domain": domain,
                    "status": edge_status,
                    "is_secondary_fault": claim.get("is_secondary_fault", False),
                    "evidence_ids": evidence_ids,
                },
            })
            if kind == "cause" and node["data"]["node_kind"] != kind:
                node["data"]["node_kind"] = "cause"
        source_id = _node_id(f"{domain}:{cause}")
        target_id = _node_id(f"{domain}:{effect}")
        edges.append({
            "id": f"edge-{index}-{source_id}-{target_id}",
            "source": source_id,
            "target": target_id,
            "type": "default",
            "data": {
                "edge_status": edge_status,
                "evidence_ids": evidence_ids,
                "domain": domain,
                "is_secondary_fault": claim.get("is_secondary_fault", False),
            },
        })
    return {"nodes": list(nodes.values()), "edges": edges}


def _build_detail(
    run_id: str,
    raw_signal: dict[str, Any],
    result: dict[str, Any],
    gateway: TrustGuardGatewayAdapter,
) -> dict[str, Any]:
    bundle = result.get("report_bundle") or {}
    report = bundle.get("report") or {}
    signature = bundle.get("signature") or {}
    verified = {tuple(edge) for edge in result.get("verified_edges", [])}
    root_causes = [
        claim for claim in result.get("claims", [])
        if (claim["from_node"], claim["to_node"]) in verified
    ]
    detail = {
        "run_id": run_id,
        "status": result["verdict"],
        "service": raw_signal.get("service", "unknown"),
        "summary": result.get("summary") or raw_signal.get("symptom", "Incident investigation"),
        "incident": raw_signal,
        "root_causes": root_causes,
        "claims": result.get("claims", []),
        "specialist_findings": result.get("specialist_findings", []),
        "causal_relationships": result.get("causal_relationships", []),
        "ruled_out_hypotheses": result.get("ruled_out", []),
        "missing_evidence_cards": result.get("missing_evidence_hints", []),
        "regulatory_notices": result.get("regulatory_notices", []),
        "security_audit": gateway.security_events,
        "evidence": gateway.evidence_records,
        "reasoning_trace": result.get("reasoning_trace", []),
        "domino_graph": _domino_graph(result),
        "usage": result.get("usage_manifest", {}),
        "report": report,
        "signature": signature,
        "report_bundle": bundle,
        "report_sha256": result.get("report_sha256", ""),
        "signature_valid": result.get("signature_valid", False),
        "confidence": result.get("confidence", 0.0),
        "secondary_fault": result.get("secondary_fault", False),
        "is_false_alarm": result.get("is_false_alarm", False),
        "verified_edges": result.get("verified_edges", []),
        "rejected_edges": result.get("rejected_edges", []),
        "unrecorded_changes": result.get("unrecorded_changes", []),
    }
    detail["approval_package"] = build_approval_package(detail)
    return detail


def _run(raw_signal: dict[str, Any], mode: str, *, practice_fixture: bool = False) -> dict[str, Any]:
    run_id = str(uuid.uuid4())
    safe_signal = _sanitize_signal(raw_signal)
    scratch = store.run_directory(run_id)
    try:
        gateway = TrustGuardGatewayAdapter(
            member2_gateway=(
                BundleEvidenceGateway(safe_signal.get("evidence"))
                if mode == "replay" and not practice_fixture else None
            ),
            storage_path=scratch,
            incident_id=run_id,
            evidence_mode="replay" if mode == "replay" else mode,
        )
        result = run_investigation(safe_signal, gateway=gateway, mode=mode)
        detail = _build_detail(run_id, safe_signal, result, gateway)
        return store.save(run_id, detail)
    finally:
        if isinstance(store, PostgresRunStore):
            shutil.rmtree(scratch, ignore_errors=True)


def _sanitize_signal(value: Any, field: str = "") -> Any:
    if isinstance(value, str):
        if field in {"timestamp", "timestamp_utc", "window_start", "window_end", "event_time"}:
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is not None and parsed.utcoffset() is not None:
                    return parsed.isoformat()
            except ValueError:
                pass
        if field in {"correlation_id", "evidence_id"} and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
            return value
        if field == "tool" and re.fullmatch(r"[a-z0-9_]{1,80}", value):
            return value
        return sanitize_untrusted_text(value).sanitized_text
    if isinstance(value, list):
        return [_sanitize_signal(item, field) for item in value]
    if isinstance(value, dict):
        return {key: _sanitize_signal(item, key) for key, item in value.items()}
    return value


@app.get("/health")
def health() -> Any:
    if isinstance(store, PostgresRunStore):
        try:
            store.check()
        except Exception:
            return JSONResponse({"status": "unavailable", "service": "CausalPin API"}, status_code=503)
    return {"status": "healthy", "service": "CausalPin API"}


@app.get("/health/database")
def database_health() -> dict[str, Any]:
    database_url = os.getenv("DATABASE_READONLY_URL")
    if not database_url:
        from pydantic import ValidationError

        try:
            from backend.verification.app.config import settings

            database_url = settings.DATABASE_READONLY_URL
        except ValidationError:
            database_url = None
    if not database_url:
        return {"status": "not_configured"}
    from backend.verification.app.gateway.database import check_database_connection

    result = check_database_connection()
    return {"status": "healthy" if result.get("connected") else "unavailable", **result}


@app.get("/api/v1/investigations")
def list_investigations() -> dict[str, Any]:
    return {"items": store.list()}


@app.get("/api/v1/investigations/{run_id}")
def get_investigation(run_id: str) -> dict[str, Any]:
    detail = store.get(run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return detail


@app.get("/api/v1/investigations/{run_id}/diagnosis.json")
def export_round1_json(run_id: str) -> dict[str, Any]:
    detail = store.get(run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return build_diagnosis(detail)


@app.get("/api/v1/investigations/{run_id}/diagnosis.md")
def export_round1_markdown(run_id: str) -> PlainTextResponse:
    detail = store.get(run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return PlainTextResponse(render_markdown(build_diagnosis(detail)), media_type="text/markdown")


@app.get("/api/v1/investigations/{run_id}/report.md")
def export_report_markdown(run_id: str) -> PlainTextResponse:
    detail = store.get(run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    report = detail.get("report") or {}
    lines = [
        f"# {report.get('summary', detail.get('summary', 'CausalPin Incident Report'))}",
        "",
        f"- Run: `{run_id}`",
        f"- Status: **{detail['status']}**",
        f"- Confidence: {detail.get('confidence', 0.0):.2f}",
        f"- Signature valid: {detail.get('signature_valid', False)}",
        "",
        "## Root causes",
    ]
    lines.extend(
        f"- {item['hypothesis']} (`{item['domain']}`; evidence: {', '.join(item['evidence_ids'])})"
        for item in detail.get("root_causes", [])
    )
    if not detail.get("root_causes"):
        lines.append("- No verified root cause.")
    lines.extend(["", "## Missing evidence"])
    lines.extend(f"- {item['hint']}: {item['needed_evidence']}" for item in detail.get("missing_evidence_cards", []))
    lines.extend(["", "## Regulatory notices"])
    lines.extend(f"- {notice}" for notice in detail.get("regulatory_notices", []))
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/markdown")


@app.get("/api/v1/investigations/{run_id}/approval.json")
def get_approval_package(run_id: str) -> dict[str, Any]:
    package = store.get_approval(run_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return package


@app.get("/api/v1/investigations/{run_id}/approval.md")
def get_approval_markdown(run_id: str) -> PlainTextResponse:
    package = store.get_approval(run_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return PlainTextResponse(render_approval_markdown(package), media_type="text/markdown")


@app.post("/api/v1/investigations/{run_id}/approval/challenge")
def challenge_approval(run_id: str, challenge: EvidenceChallengeRequest) -> dict[str, Any]:
    package = store.get_approval(run_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    try:
        return challenge_approval_package(package, challenge.excluded_evidence_ids)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/api/v1/investigations/{run_id}/approval/decision")
def decide_approval(run_id: str, decision: ApprovalDecisionRequest, request: Request) -> dict[str, Any]:
    try:
        package = store.decide_approval(
            run_id,
            decision.choice,
            request.headers.get("x-causalpin-actor-id", ""),
            request.headers.get("x-causalpin-actor-name", ""),
            request.headers.get("x-causalpin-actor-role", ""),
            decision.comment,
        )
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return package


@app.get("/api/v1/investigations/{run_id}/evidence")
def get_investigation_evidence(run_id: str) -> dict[str, Any]:
    detail = store.get(run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    audit_by_id = {
        event["evidence_id"]: event
        for event in detail.get("security_audit", [])
        if event.get("evidence_id")
    }
    evidence = []
    for record in detail.get("evidence", []):
        audit = audit_by_id.get(record.get("evidence_id"), {})
        evidence.append({
            **record,
            "source_ref": record.get("source_reference", ""),
            "timestamp_utc": record.get("event_time", ""),
            "redacted_content": record.get("content", ""),
            "injection_flagged": bool(audit.get("injection_flagged", False)),
            "redaction_counts": {
                kind: count
                for kind, count in audit.get("redaction_counts", {}).items()
                if count > 0
            },
            "status": "OK" if record.get("content") else "MISSING",
        })
    return {
        "run_id": run_id,
        "evidence": evidence,
        "reasoning_trace": detail.get("reasoning_trace", []),
    }


@app.get("/api/v1/scenarios")
def list_scenarios() -> dict[str, Any]:
    return {"items": SCENARIO_METADATA}


@app.post("/api/v1/scenarios/{scenario_id}/run")
def run_scenario(scenario_id: str, request: ScenarioRunRequest) -> dict[str, Any]:
    fixture = SCENARIOS.get(scenario_id)
    if fixture is None:
        raise HTTPException(status_code=404, detail="Scenario not found")
    detail = _run(dict(fixture), request.mode, practice_fixture=True)
    return {"run_id": detail["run_id"], "status": detail["status"]}


@app.post("/api/v1/investigations")
def create_investigation(request: InvestigationRequest) -> dict[str, Any]:
    detail = _run(request.signal, request.mode)
    return {"run_id": detail["run_id"], "status": detail["status"]}


@app.get("/api/v1/usage-report")
def usage_report() -> dict[str, Any]:
    items = store.list()
    details = [store.get(item["run_id"]) for item in items]
    manifests = [item.get("usage", {}) for item in details if item]
    models = sorted({manifest.get("model_version", "unknown") for manifest in manifests})
    external_services = sorted({
        service
        for manifest in manifests
        for service in manifest.get("external_services", [])
    })
    if not external_services:
        external_services = ["None in replay mode"] if all(
            manifest.get("exact_mode") == "replay" for manifest in manifests
        ) else ["LLM provider may be external"]
    return {
        "total_runs": len(items),
        "models_used": models,
        "total_tool_calls": sum(manifest.get("tool_calls", 0) for manifest in manifests),
        "total_tokens_saved_by_triage": sum(manifest.get("tokens_saved_by_triage", 0) for manifest in manifests),
        "external_services": external_services,
    }


@app.post("/api/v1/investigations/{run_id}/verify-signature")
async def verify_stored_signature(run_id: str, request: Request) -> dict[str, Any]:
    detail = store.get(run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    bundle = detail.get("report_bundle") or {}
    report = bundle.get("report")
    signature = bundle.get("signature")
    if not isinstance(report, dict) or not isinstance(signature, dict):
        raise HTTPException(status_code=409, detail="No signed report is stored for this run")

    raw_body = await request.body()
    payload: Any = None
    if raw_body.strip():
        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError as error:
            raise HTTPException(status_code=422, detail="Expected valid JSON.") from error
        if not isinstance(payload, dict):
            raise HTTPException(status_code=422, detail="Expected a report object")

    candidate_report = report
    if isinstance(payload, dict) and payload:
        candidate_report = payload.get("report") if isinstance(payload.get("report"), dict) else payload

    valid = Ed25519Signer().verify_report(
        report=candidate_report,
        signature_data=signature,
        public_key_path=None if Ed25519Signer.environment_key_pair() else str(key_dir() / "member2_public.pem"),
    )
    response = {"signature_valid": valid}
    if not valid:
        response["tamper_reason"] = "The supplied report does not match the stored Ed25519 signature."
    return response
