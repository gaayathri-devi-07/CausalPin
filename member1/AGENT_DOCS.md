# Member 1 Investigation Engine

## LangGraph flow

```text
normalize signal -> deterministic triage -> conditional route
                                         | false alarm: skip specialists
                                         | incident: plan and parallel fan-out
                                         v
  9 specialists -> multi-fault check -> source-backed temporal/DAG validation
                                         -> TrustGuard gateway -> signed verdict
```

The nine independently activated specialists are `infrastructure`, `iam_access`, `gcp_platform`, `api_availability`, `sql_query`, `schema_contract`, `semantic_drift`, `data_quality`, and `application_code`. Each has a distinct strategy, approved evidence tool set, evidence requirements, activation rules, and deterministic replay behavior. Infrastructure covers database reliability and network/service failover; Data Quality covers pipeline, lineage, and reconciliation; Application Code retains frontend/API contract and application-security responsibilities. Infrastructure and GCP, and SQL and Semantic Drift, have separate activation paths.

The coordinator executes the compiled LangGraph workflow and runs selected specialists concurrently under `SPECIALIST_MAX_CONCURRENCY`. Model output must validate against `SpecialistResponse`; every evidence reference must be present in records collected for the run. The coordinator derives source ordering from all cited event timestamps, rejects overlapping/contradictory time ranges and missing timestamps, and passes the full source groups to Member 2. Source ordering is necessary consistency evidence only; it is not itself proof of a causal mechanism. Replay uses deterministic fixtures and makes no provider requests.

## Modes and configuration

- `replay`: deterministic scenario/tool fixtures, zero external model calls, no database URL or API key required.
- `live`: live read-only evidence through Member 2's validated SQL gateway plus the configured Gemini or Anthropic model.
- `ollama`: live read-only evidence plus a local Ollama model.

Set `LLM_PROVIDER`, `LLM_MODEL`, and the matching `GOOGLE_API_KEY` / `GEMINI_API_KEY` or `ANTHROPIC_API_KEY` in the ignored root `.env`. The adapter checks provider model availability before inference, uses bounded retries, validates structured output, and never falls back to replay or another model. Ollama uses `OLLAMA_BASE_URL` and a locally installed model. Configure both `LLM_INPUT_USD_PER_MILLION` and `LLM_OUTPUT_USD_PER_MILLION` plus a documented `LLM_PRICING_SOURCE` before cost calculation. The usage manifest distinguishes model calls, physical provider attempts/retries, valid responses, failures, actual/estimated token usage, and unknown usage (`null`).

Live evidence requires `DATABASE_READONLY_URL` and the deployment-provided `incident_evidence` table with columns `evidence_id`, `service`, `source_type`, `source_reference`, timezone-aware `event_time`, and `content`. Supported `source_type` values are `frontend`, `application`, `database`, `pipeline`, `infrastructure`, and `iam`. The Member 1 live adapter calls only Member 2's validated SELECT-only query function. It fetches source events in the requested window, requires valid timestamps, and has no replay fallback. The table and sample records are not included in this repository.

## TrustGuard boundary

`TrustGuardGatewayAdapter` is the integration point to Member 2. Database modules are imported lazily only for explicitly selected live mode. Replay still calls Member 2's `SecurityPipeline`, run-scoped JSONL evidence/provenance ledger, proof verifier, Ed25519 signer, and report service. Signal text is sanitized before provider prompts and signed report summaries; evidence is masked and injection-screened before model reasoning. Suspicious evidence cannot support a verified claim. Member 2 checks incident ownership, source trust, complete source-group provenance, temporal bounds, and causal graph cycles; time ordering alone does not establish causation.

## Concurrency benchmark

Run the reproducible controlled workload from the repository root:

```powershell
python -m member1.benchmark_specialists --delay-ms 50 --concurrency 4
```

The script measures per-specialist latency, total latency, measured peak in-flight specialists, speedup, and orchestration-overhead estimates for identical sequential and concurrent replay workloads. It uses a fixed synthetic evidence delay and makes zero provider calls; its latency is not a prediction of Gemini or PostgreSQL performance.

## Container startup

The root `docker-compose.yml` includes PostgreSQL, the FastAPI backend, and the Next.js frontend. Docker startup is currently unverified. For replay without PostgreSQL, configure a local `AUTH_SESSION_SECRET` in `.env`, then run `docker compose up --build -d backend frontend`. To start PostgreSQL too, configure admin/reader passwords and `DATABASE_READONLY_URL_DOCKER`, then run `docker compose up --build -d`. The init SQL creates a read-only role only; teams must provide the `incident_evidence` schema and records before live investigation.

## Example

```python
from member1.coordinator import run_investigation
from member1.gateway_client import MockGatewayClient

result = run_investigation(
    {"service": "api", "metric": "latency", "symptom": "HTTP 429"},
    gateway=MockGatewayClient(),
    mode="replay",
)
```

Use `TrustGuardGatewayAdapter` with `evidence_mode="replay"` for local Member 2 verification and signing. For live or Ollama workflows, use `evidence_mode="live"` and configure the database source contract above. `reasoning_trace`, typed `specialist_findings`, source-backed causal relationships, and `usage_manifest` are included in the investigation result.
