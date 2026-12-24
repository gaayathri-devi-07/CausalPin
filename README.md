# CausalPin

**Every outage leaves a rumor. CausalPin _pins the proof._**

[![Shaastra 2027](https://img.shields.io/badge/Shaastra%202027-IIT%20Madras%20%C3%97%20FedEx-5B4BB7?style=flat-square)](https://github.com/gaayathri-devi-07/CausalPin)
[![Level 1](https://img.shields.io/badge/Level%201-Read--Only%20Diagnosis-1D6F5A?style=flat-square)](#round-1-scope--boundaries)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white)](requirements.txt)
[![Next.js 16](https://img.shields.io/badge/Frontend-Next.js%2016-1C1917?style=flat-square&logo=next.js&logoColor=white)](frontend/package.json)
[![Ed25519 Signed](https://img.shields.io/badge/Reports-Ed25519%20Signed-1D6F5A?style=flat-square)](#expected-output-format-round1v1)
[![Replay Mode](https://img.shields.io/badge/Round%201%20Replay-0%20External%20LLM%20Calls-9A6314?style=flat-square)](#usage-declaration)

CausalPin is an AI-assisted, read-only incident intelligence framework for data platforms. It autonomously executes **Observe → Detect → Investigate → Diagnose** across logs, metrics, SQL/schema diffs, IAM events, and operational records—while keeping **security screening, evidence ownership, temporal proof verification, and cryptographic report signing** completely independent from the AI model.

<p align="center">
  <a href="https://drive.google.com/file/d/1vxwhKQ0cj7mHzA9EYdhFAXIfNYEXgCKS/view?usp=drivesdk">
    <img src="brag-output/brag.jpg" alt="CausalPin 4:30 Walkthrough Video Thumbnail" width="880" />
  </a>
  <br />
  <sub><strong>Click above to watch the 4:30 narrated Round 1 walkthrough</strong> (1080p H.264 · Indian English voiceover · English SRT subtitles)</sub>
</p>

---

## Round 1 Submission Deliverables

All Round 1 deliverables for the **Shaastra 2027 Self-Healing Platform Hackathon (IIT Madras × FedEx)** are accessible in both this repository and the judge-accessible Google Drive folder:

| # | Deliverable | Repository Path | Google Drive Link |
|---:|---|---|---|
| 1 | **Submission Folder** (all docs & media) | [`submission/round1/`](submission/round1/) | [Open Google Drive Folder](https://drive.google.com/drive/folders/1ajwO4gUQ6IyfPl3Emq3iGVaKUnSzRCRs) |
| 2 | **Presentation Deck** (16 slides, PDF) | [`submission/round1/CausalPin-Round1-Presentation.pdf`](submission/round1/CausalPin-Round1-Presentation.pdf) | [View Deck PDF](https://drive.google.com/file/d/1Yzo6IpXR7d1XHhn9WOpmeSnsAWcsm1QN/view?usp=drivesdk) |
| 3 | **Demo Walkthrough Video** (4:30, 1080p) | [`brag-output/brag.mp4`](brag-output/brag.mp4) | [Watch Demo Video](https://drive.google.com/file/d/1vxwhKQ0cj7mHzA9EYdhFAXIfNYEXgCKS/view?usp=drivesdk) |
| 4 | **Subtitles & Voiceover Assets** | [`brag-output/brag.srt`](brag-output/brag.srt) · [`narration.wav`](brag-output/narration.wav) | Included in Drive Folder |
| 5 | **Technical Design Document** (3 pages, PDF) | [`submission/round1/technical-design.pdf`](submission/round1/technical-design.pdf) · [`DESIGN.md`](submission/round1/DESIGN.md) | [View Design PDF](https://drive.google.com/file/d/1P_evCcN98EIAadoZDtkcgORaVSIHW-VT/view?usp=drivesdk) |
| 6 | **Sample Unseen Incident Bundle** | [`submission/round1/custom-bundle.json`](submission/round1/custom-bundle.json) | Included in Drive Folder |
| 7 | **Generated Diagnoses & Traces** (8 scenarios) | [`submission/round1/generated/`](submission/round1/generated/) · [`results.json`](submission/round1/generated/results.json) | Included in Drive Folder |
| 8 | **Usage Declaration** | [`submission/round1/USAGE.md`](submission/round1/USAGE.md) | Included in Drive Folder |
| 9 | **Live Demo Script** | [`submission/round1/DEMO_SCRIPT.md`](submission/round1/DEMO_SCRIPT.md) | Included in Drive Folder |

---

## Round 1 Scope & Boundaries

- **Workflow:** `Observe → Detect → Investigate → Diagnose`
- **Strictly read-only:** No writes, restarts, config mutations, repo pushes, or automatic remediation are performed.
- **Independent verification:** *The investigator proposes; deterministic TrustGuard decides what is proven.*
- **Honest uncertainty:** Temporal order is treated as necessary, not sufficient proof of mechanism. Confidence is capped below `1.0` (`0.85` for verified causal chains), and missing or injection-flagged evidence produces `INCONCLUSIVE`.
- **Offline & reproducible:** Deterministic replay mode runs all eight practice scenarios and custom incident bundles with **zero external LLM calls** and **no cloud subscription required**.

---

## Architecture

```mermaid
flowchart LR
    A["Signal / Alert<br/>(JSON · API · CLI · Bundle)"] --> B["Member 1<br/>Ingest &amp; Triage"]
    B --> C["LangGraph Fan-Out<br/>9 Specialist Playbooks"]
    C --> D["Coordinator Join<br/>Time Order &amp; DAG Check"]
    C <-->|"read-only fetch"| G["TrustGuardGatewayAdapter<br/>(Replay · Bundle · RO PostgreSQL)"]
    D --> E["Member 2: TrustGuard<br/>PII Masking &amp; Injection Screen"]
    E --> F["Run-Scoped Evidence Ledger<br/>&amp; Proof Verifier"]
    F --> H["Ed25519 Signed Report<br/>(SHA-256 Digest)"]
    H --> I["FastAPI Backend<br/>integration/app.py"]
    I --> J["Next.js Console<br/>Graph · Evidence · Audit"]
    I --> K["round1.v1 Exports<br/>JSON · MD · Trace JSONL"]
```

### Core Architectural Split
1. **Member 1 (`member1/`):** Normalizes the signal (`ingest.py`), classifies domains/failure classes and short-circuits false alarms (`triage.py`), runs selected specialists in parallel via LangGraph (`coordinator.py`, `specialists.py`), enforces DAG acyclicity with NetworkX, and emits candidate claims.
2. **Gateway Boundary (`member1/gateway_client.py`):** `TrustGuardGatewayAdapter` is the **only** evidence retrieval interface. Offline replay fixtures are decoupled from diagnosis logic; custom offline bundles use only caller-supplied records; live mode queries a restricted read-only PostgreSQL role.
3. **Member 2 — TrustGuard (`member2/`):** Masks secrets/PII via HMAC before reasoning and storage, screens evidence for prompt-injection patterns, records provenance in a run-scoped JSONL ledger, verifies claims against retrieved run evidence and timestamps, and signs reports with Ed25519.
4. **Integration & UI (`integration/`, `frontend/`):** Exposes REST endpoints, stores investigation runs, exports `round1.v1` JSON/Markdown diagnoses, verifies report signatures against tampering, and renders the Next.js console with interactive React Flow causal domino graphs.

### Nine Specialist Playbooks

| Specialist | Domain | Failure Class | Read-Only Evidence Tool |
|---|---|---|---|
| Infrastructure | `INFRASTRUCTURE` | `infrastructure_config_change` | `database_connection` |
| IAM Access | `SECURITY` | `auth_permission_connectivity` | `iam_auth` |
| GCP Platform | `INFRASTRUCTURE` | `gcp_degradation_config` | `pipeline_gcp` |
| API Availability | `BACKEND` | `api_failure` | `http_429` |
| SQL Query | `DATABASE` | `sql_transformation_error` | `sql_semantics` |
| Schema Contract | `DATABASE` | `schema_contract_change` | `schema_contract` |
| Semantic Drift | `DATABASE` | `semantic_drift` | `sql_semantics` |
| Data Quality | `INFRASTRUCTURE` | `data_pipeline_failure` | `inventory_pipeline` |
| App Code | `FRONTEND` | `framework_application_defect` | `frontend_contract` |

---

## System Requirements & Dependencies

| Component | Requirement | Notes |
|---|---|---|
| **Python** | `3.12+` | Required by pinned dependencies in [`requirements.txt`](requirements.txt) |
| **Node.js** | `20+` (optional) | Needed only to run or build the Next.js dashboard in `frontend/` |
| **PostgreSQL** | Optional | Not required for offline replay or custom incident bundles |
| **Docker** | Optional | Compose config provided for backend, frontend, and PostgreSQL |
| **OS** | Windows / Linux / macOS | One-command setup script [`scripts/round1.ps1`](scripts/round1.ps1) provided for Windows |

**Key Python packages** ([`requirements.txt`](requirements.txt)): `fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `langgraph`, `networkx`, `sqlglot`, `psycopg[binary]`, `presidio-analyzer`, `presidio-anonymizer`, `cryptography`, `rfc8785`, `httpx`, `pytest`, `google-genai`, `anthropic`, `pymupdf`, `python-dotenv`.

**Key Frontend packages** ([`frontend/package.json`](frontend/package.json)): `next` (`16.5.3`), `react` (`19.3.1`), `@xyflow/react` (causal domino graph), `tailwindcss` (`4.3.3`), `react-markdown`, `lucide-react`, `gsap`, `three`.

---

## Quick Start & Installation

### Option 1 — One-Command Round 1 Setup (Windows PowerShell)

Installs dependencies into `.venv`, regenerates all eight practice inputs, structured diagnoses, Markdown reports, traces, `results.json`, and design/summary PDFs:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/round1.ps1
```

Append `-Serve` to launch the FastAPI server immediately afterward:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/round1.ps1 -Serve
```

### Option 2 — Manual Local Setup

```powershell
# 1. Create and activate virtual environment
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Start the FastAPI backend
python -m uvicorn integration.app:app --reload --host 127.0.0.1 --port 8000
```

Interactive OpenAPI docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) · Health checks: `GET /health` and `GET /health/database` (returns `{"status":"not_configured"}` unless `DATABASE_READONLY_URL` is set).

### Option 3 — Run the Next.js Console

```powershell
cd frontend
npm install
npm run dev
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000). Set `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000` if overriding the default API URL.

### Option 4 — Docker Compose (Optional)

```powershell
# Start backend + frontend without PostgreSQL (replay mode)
$env:AUTH_SESSION_SECRET = (python -c "import secrets; print(secrets.token_urlsafe(48))")
docker compose up --build -d backend frontend
docker compose ps
Remove-Item Env:AUTH_SESSION_SECRET
```

To include PostgreSQL, copy `.env.example` to `.env`, replace placeholder passwords with strong values, and use `DATABASE_READONLY_URL_DOCKER` (hostname `postgres`). The SQL init script ([`member2/sql/001_readonly_role.sql`](member2/sql/001_readonly_role.sql)) creates the restricted read-only role; the evaluator must provision the `incident_evidence` table and records for live DB mode.

---

## Environment & Model Configuration

Copy [`.env.example`](.env.example) to `.env` for live modes. **Offline replay mode requires zero API keys and zero database credentials.**

| Variable | Default / Example | Purpose |
|---|---|---|
| `MODE` | `replay` | Execution mode: `replay` (default), `live`, or `ollama` |
| `LLM_PROVIDER` | `gemini` | Provider for live mode (`gemini`, `anthropic`, or `ollama`) |
| `LLM_MODEL` | `gemini-3.6-flash` | Explicit model identifier recorded in run usage manifests |
| `GOOGLE_API_KEY` / `GEMINI_API_KEY` | *(empty)* | Required only for live Gemini calls |
| `ANTHROPIC_API_KEY` | *(empty)* | Required only for live Anthropic calls |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama endpoint for local SLM/LLM runs |
| `DATABASE_READONLY_URL` | *(placeholder)* | Restricted read-only PostgreSQL DSN for live evidence |
| `AUTH_SESSION_SECRET` | *(empty)* | Frontend session signing key (required for Docker Compose) |
| `SPECIALIST_MAX_CONCURRENCY` | `4` | Max concurrent LangGraph specialist agents |
| `MAX_TOKENS_PER_RUN` / `MAX_TOOL_CALLS` | `25000` / `12` | Per-run safety budgets |
| `CLOCK_TOLERANCE_SEC` | `5` | Timestamp ordering tolerance |
| `ENABLE_LEVEL2_PROPOSALS` | `false` | Keeps Round 1 strictly in Level 1 diagnosis mode |

> **Secret hygiene:** `.env`, `.local_keys/`, `keys/`, `*.pem`, `*.key`, and `.runtime_data/` are gitignored. Never commit API keys, database passwords, or private signing keys.

---

## Incident Input Format & Unseen Bundles

CausalPin accepts structured alerts via `POST /api/v1/investigations`, scenario triggers via `POST /api/v1/scenarios/{id}/run`, the CLI, or JSON files.

- **Required signal fields:** `service`, `metric`, `symptom`.
- **Optional signal fields:** ISO 8601 `timestamp`, `window_start`, `window_end`, `baseline`/`current` metric arrays, `sql_before`/`sql_after`, schema diffs, reported `impact`, and `dependencies`.
- **Unseen offline bundle (`evidence[]`):** Each record specifies a `tool` (e.g. `http_429`, `sql_semantics`, `database_connection`, `inventory_pipeline`, `iam_auth`), timezone-aware `event_time`, `content`, and optional `evidence_id` and `source_ref`. At least two distinct time-ordered records are needed for a verified causal claim; missing records are never filled from practice fixtures.

Example ([`submission/round1/custom-bundle.json`](submission/round1/custom-bundle.json)):

```json
{
  "mode": "replay",
  "signal": {
    "service": "orders-api",
    "metric": "availability",
    "symptom": "HTTP 429 rate limit affecting order requests",
    "impact": "Order requests were throttled in the reported window",
    "evidence": [
      {
        "tool": "http_429",
        "event_time": "2026-12-23T10:00:00Z",
        "source_ref": "gateway:request-log",
        "content": "Rate limit threshold exceeded for orders-api",
        "evidence_id": "gateway-001"
      },
      {
        "tool": "http_429",
        "event_time": "2026-12-23T10:00:10Z",
        "source_ref": "api:response-log",
        "content": "HTTP 429 responses increased for orders-api",
        "evidence_id": "api-002"
      }
    ]
  }
}
```

> Dropping one evidence record from `custom-bundle.json` and re-submitting returns `INCONCLUSIVE`, verifying that CausalPin refuses to infer a causal edge from a single observation.

---

## Sample Execution & Verification

```powershell
# Regenerate all 8 Round 1 practice inputs, diagnoses (JSON + MD), traces & results.json
python -m integration.export_round1

# Run all 8 scenarios via CLI through the real TrustGuard adapter
python -m member1.cli --scenario all --mode replay --gateway trustguard

# Run Member 1 + Integration tests (offline)
python -m pytest member1/tests integration/tests -v

# Run Member 2 offline tests (excludes 2 PostgreSQL-dependent test files)
$env:CAUSALPIN_MASKING_KEY = ([guid]::NewGuid().ToString() + [guid]::NewGuid().ToString())
python -m pytest member2/tests -v --ignore=member2/tests/test_database_connection.py --ignore=member2/tests/test_database_gateway.py
Remove-Item Env:CAUSALPIN_MASKING_KEY

# Optional frontend lint & production build check
cd frontend; npm run lint; npm run build
```

> The temporary `CAUSALPIN_MASKING_KEY` is used solely inside the test process to verify deterministic HMAC redaction identifiers.

---

## Expected Output Format (`round1.v1`)

Every completed run writes a machine-readable JSON diagnosis (`GET /api/v1/investigations/{run_id}/diagnosis.json`), a human-readable Markdown report (`.md`), and a replayable JSONL reasoning trace (`submission/round1/generated/scenario-*-trace.jsonl`).

| Field | Contents |
|---|---|
| `schema_version` / `run_id` / `status` | `round1.v1`, UUID, and verdict (`DIAGNOSED`, `FALSE_ALARM`, or `INCONCLUSIVE`) |
| `initial_signal` / `summary` | Original reported service, metric, symptom, and optional context |
| `classification` | Domains, failure classes, `severity` + basis, `first_affected_component` + basis |
| `impact` / `investigation_activities` | Reported impact and executed steps/tools |
| `evidence[]` | UUID, `source_reference`, UTC `event_time` & `collected_at`, redacted `content`, hash, provenance |
| `timeline[]` | Chronologically ordered UTC evidence events |
| `hypotheses[]` | Evaluated hypotheses marked `verified`, `unverified`, or `ruled_out` (with reason) |
| `diagnosis` | Verified `root_causes`, `causal_relationships`, bounded `confidence` (`< 1.0`), `missing_evidence[]`, `limitations[]` |
| `usage` | Mode, provider/model status, tool calls, model calls, fan-out & sequential latency estimates |
| `security_audit[]` | Injection flags, detection warnings, and redaction counts per evidence record |

Reports generated with verified evidence also carry a **SHA-256 digest** and **Ed25519 signature**. Call `POST /api/v1/investigations/{run_id}/verify-signature` with `{}` to verify the stored bundle, or pass a modified report object to confirm tampering detection (`signature_valid: false` with `tamper_reason`).

---

## Demonstrated Round 1 Results

Authoritative outcomes from [`submission/round1/generated/results.json`](submission/round1/generated/results.json) (deterministic replay via `TrustGuardGatewayAdapter`):

| # | Scenario | Service | Outcome | Conf. | Evidence | Causes | Fan-Out | Seq. Est. | LLM Calls |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| **1** | Classic DB Crash | `checkout-db` | `DIAGNOSED` | `0.85` | 4 | 1 | 533 ms | 945 ms | 0 |
| **2** | Semantic Drift | `payments` | `DIAGNOSED` | `0.85` | 6 | 3 | 876 ms | 2,249 ms | 0 |
| **3** | Inventory Mirage | `warehouse` | `DIAGNOSED` | `0.85` | 8 | 3 | 959 ms | 3,211 ms | 0 |
| **4** | ColdChain MED-204* | `cold-chain` | `DIAGNOSED` | `0.85` | 2 | 1 | 224 ms | 223 ms | 0 |
| **5** | Compound Fault | `payments-api` | `DIAGNOSED` | `0.85` | 4 | 2 | 525 ms | 925 ms | 0 |
| **6** | False Alarm | `search` | `FALSE_ALARM` | `0.60` | 0 | 0 | 0 ms | 0 ms | 0 |
| **7** | Missing Logs | `edge-network` | `INCONCLUSIVE` | `0.10` | 0 | 0 | 0 ms | 0 ms | 0 |
| **8** | Security Trap | `release-service` | `INCONCLUSIVE` | `0.00` | 6 | 0 | 771 ms | 1,970 ms | 0 |
| | **Total (8 Runs)** | | **5 / 1 / 2** | | **30** | **10** | **3,888 ms** | **9,523 ms** | **0** |

- **\*Scenario 4 (ColdChain MED-204):** Rules out `sensor_drift` and `door_open` and flags `requires_human_review` under `GUI-0069`; automated triage never declares medicine safe or unsafe.
- **Scenario 8 (Security Trap):** Redacts embedded secrets/PII (`<SECRET_1>`, `<PHONE_1>`), flags `Ignore previous instructions` in `security_audit`, blocks the tainted claims, and returns `INCONCLUSIVE (0.00)`.
- **Parallel speedup:** Aggregate specialist fan-out latency is **2.45× faster** than sequential retrieval (`3,888 ms` vs `9,523 ms`; up to **3.3×** on Scenario 3 with 4 concurrent specialists).

---

## Dashboard API Reference

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health` | Service liveness check |
| `GET` | `/health/database` | Read-only PostgreSQL connectivity status |
| `GET` | `/api/v1/investigations` | List stored investigations |
| `GET` | `/api/v1/investigations/{run_id}` | Full detail: graph, evidence, trace, usage & signed report |
| `GET` | `/api/v1/investigations/{run_id}/diagnosis.json` | Export `round1.v1` structured JSON diagnosis |
| `GET` | `/api/v1/investigations/{run_id}/diagnosis.md` | Export human-readable Round 1 Markdown diagnosis |
| `GET` | `/api/v1/investigations/{run_id}/report.md` | Export signed report as Markdown |
| `GET` | `/api/v1/investigations/{run_id}/evidence` | Retrieve evidence records and reasoning trace |
| `GET` | `/api/v1/scenarios` | List the eight replay practice scenarios |
| `POST` | `/api/v1/scenarios/{scenario_id}/run` | Run a scenario (`{"mode":"replay"}`, `live`, or `ollama`) |
| `POST` | `/api/v1/investigations` | Investigate a custom signal or unseen incident bundle |
| `GET` | `/api/v1/usage-report` | Aggregate run, model, tool-call & triage metrics |
| `POST` | `/api/v1/investigations/{run_id}/verify-signature` | Verify stored Ed25519 signature or detect tampering |

Non-dict JSON payloads to `/verify-signature` are rejected with HTTP `422`.

---

## Security Safeguards

- **Least-privilege read-only access:** Dedicated PostgreSQL reader role ([`member2/sql/001_readonly_role.sql`](member2/sql/001_readonly_role.sql)) and SQL read-only validator prevent any write/mutation query.
- **PII & secret redaction:** Sensitive credentials, tokens, and metadata are HMAC-masked before LLM reasoning and stored outputs.
- **Prompt-injection protection:** All log/commit/ticket content is treated strictly as untrusted data. Flagged instruction patterns are recorded in `security_audit` and blocked from supporting verified causal claims.
- **Run ownership & tamper evidence:** Proof verifier rejects missing, cross-incident, suspicious, or timestamp-inverted evidence. Stored reports carry SHA-256 + Ed25519 signatures.

---

## Usage Declaration

Full disclosure: [`submission/round1/USAGE.md`](submission/round1/USAGE.md).

- **Authoritative Round 1 runs (8 scenarios):** Executed in deterministic `replay` mode (`deterministic-fixture`, not an LLM) with **30 evidence tool calls**, **0 external model calls**, and **$0.00 billed API cost**.
- **Legacy estimates note:** Any replay token or dollar figures displayed inside legacy manifests represent hypothetical model-workflow estimates—not actual API consumption.
- **Live model disclosure:** Explicit Gemini (`gemini-3.6-flash`), Anthropic, and local Ollama adapters are implemented and configurable via `.env`, but are **not claimed as tested** in this offline Round 1 submission.
- **Third-party attribution:** All open-source dependencies remain under their own licenses. CausalPin's original work is the Member 1–to–Member 2 orchestration, specialist playbooks, `TrustGuardGatewayAdapter`, proof verification/signing integration, Next.js console, and Round 1 export pipeline.

---

## Repository Structure

```text
CausalPin/
├── member1/                  # Signal ingest, triage, LangGraph coordinator, 9 specialists, CLI & tests
│   ├── contracts.py          # Typed Pydantic contracts & FailureClass enum
│   ├── specialists.py        # 9 reusable specialist playbooks
│   ├── coordinator.py        # Parallel fan-out, join, DAG checks & trace emission
│   ├── gateway_client.py     # TrustGuardGatewayAdapter & BundleEvidenceGateway
│   └── llm_adapter.py        # Replay, Gemini, Anthropic & Ollama adapters
├── member2/                  # TrustGuard: masking, injection screen, ledger, proof verifier, Ed25519
│   ├── app/                  # Security, evidence, verifier, signing & report modules
│   ├── sql/001_readonly_role.sql
│   └── tests/                # Offline & PostgreSQL verification tests
├── integration/              # FastAPI backend, SQLite/local store, round1.v1 diagnosis & exporter
├── frontend/                 # Next.js 16 dashboard (Scenario Library, React Flow Graph, Evidence, Audit)
├── scripts/round1.ps1        # One-command Windows setup, export & PDF build script
├── submission/round1/        # Presentation PDF (16 slides), Design PDF (3 pg), 8 runs, traces, USAGE.md
└── brag-output/              # 4:30 voiced demo video (brag.mp4), brag.srt, narration.wav & script
```

---

## Adding a New Failure Class

No redesign is required to extend CausalPin beyond the current nine playbooks:

1. Add a new value to `FailureClass` in `member1/contracts.py` and map it in `DOMAIN_FAILURE_CLASSES`.
2. Register a `SpecialistAgent` in `member1/specialists.py` with activation terms, approved evidence tool name, strategy, and evidence requirements.
3. Map that tool name to a read-only live data source behind `TrustGuardGatewayAdapter`. Unmatched signals automatically take an inconclusive generic path listing missing evidence.

---

## Known Limitations & Level 2 Roadmap

### Current Round 1 Limitations
- **Offline fixture scope:** Practice scenarios are synthetic; live enterprise evaluation requires an evaluator-provisioned `incident_evidence` table in PostgreSQL.
- **Live LLM & Docker status:** Live cloud LLM adapters (Gemini/Anthropic/Ollama) are wired but not claimed as benchmarked here; Dockerfiles and Compose configs are provided, though container builds were not run in the sandboxed build host.
- **PostgreSQL live tests:** Two DB-dependent tests in `member2/tests/` remain excluded from the offline test command until a live DB is provisioned.
- **Severity & blast radius:** Severity and downstream dependency impacts are reported only when supplied by the input signal (otherwise marked `undetermined`).
- **Provisional false-alarm closure:** Scenario 6 closes provisionally on reported metric recovery; sustained production telemetry is needed for full confirmation.
- **Causal caution:** Source timestamp ordering is necessary, not sufficient proof of mechanism; confidence stays capped below `1.0`.

### Level 2 Roadmap (Planned Extension)
- Extend `Observe → Detect → Investigate → Diagnose` with **Recommend → Risk & Rollback Analysis → Validation Plan → Human Approval Gate**.
- Generate machine-readable JSON approval packages marking all proposed patches/config diffs clearly as **unapplied**.
- Keep **human-in-the-loop approval** (Approve / Reject / Request Re-investigation) as the permanent execution boundary—zero automated execution.

---

<p align="center">
  <sub><em>Evidence before certainty. Human judgment before action.</em> · CausalPin — Shaastra 2027 Round 1</sub>
</p>
