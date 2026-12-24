# CausalPin

CausalPin is an AI-assisted incident investigation system that builds evidence-backed causal explanations while keeping verification, evidence integrity, and signing independent from the model. The Member 1 investigation engine normalizes an alert, triages it, and dispatches relevant specialists; `TrustGuardGatewayAdapter` then bridges it to Member 2's security, evidence, proof verification, signing, and report modules. The FastAPI server exposes investigations to the Next.js dashboard in `frontend/`.

## Hackathon Round 1

The [4:30 voiced application walkthrough](brag-output/brag.mp4) shows the live frontend and API, scenario replay, evidence, causal graphs, uncertainty, security audit, and usage. It includes an Indian English female narration and an English subtitle track. The [standalone subtitles](brag-output/brag.srt), [narration WAV](brag-output/narration.wav), and [timed script](brag-output/voiceover-script.md) are available for review and editing.

The [Round 1 submission pack](submission/round1/README.md) contains the technical design, a recorded-demo guide, a sample unseen incident bundle, and generated practice diagnoses. Round 1 runs Observe → Detect → Investigate → Diagnose. It reports missing evidence and caps diagnostic confidence even when ledger checks pass. Replay practice fixtures are synthetic sources; custom replay inputs use only the evidence records supplied in the bundle.

Generate all eight practice outputs with one command after installing dependencies:

```powershell
python -m integration.export_round1
```

On Windows, a fresh checkout can install dependencies, regenerate outputs and build the PDFs in one command: `powershell -ExecutionPolicy Bypass -File scripts/round1.ps1`. Add `-Serve` to start the API after generation.

For a custom incident, POST a JSON body shaped like [custom-bundle.json](submission/round1/custom-bundle.json) to `/api/v1/investigations`. `GET /api/v1/investigations/{run_id}/diagnosis.json` gives the `round1.v1` schema and `.md` gives a readable review. The incident signal alone is insufficient for a verified cause: include timestamped source records with a matching evidence `tool`, or configure live read-only evidence. The current proof check validates source references and temporal consistency; time order alone is not proof of a causal mechanism.

## Architecture

```text
Alert / scenario
    -> Member 1 ingest, deterministic triage, specialists, and reasoning trace
    -> TrustGuardGatewayAdapter
    -> Member 2 security screening and masking
    -> Member 2 evidence collection and run-scoped JSONL ledger
    -> Member 2 proof verification
    -> signed diagnosis report (Ed25519)
    -> integration FastAPI API -> Member 3 dashboard
```

In replay mode, the scenario fixtures provide offline evidence and the gateway uses Member 2's local verification and signing modules. PostgreSQL is not required for replay or for running the integration API's scenario investigations.

## Local setup and verification

Use Python 3.12 or newer (the Member 1 requirements pin NetworkX 3.7). From the repository root in Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Run the standalone Member 1 and integration tests:

```powershell
python -m pytest member1/tests integration/tests -v
```

Run Member 2's offline tests while excluding its two PostgreSQL-dependent test files:

```powershell
$env:CAUSALPIN_MASKING_KEY = ([guid]::NewGuid().ToString() + [guid]::NewGuid().ToString())
python -m pytest member2/tests -v --ignore=member2/tests/test_database_connection.py --ignore=member2/tests/test_database_gateway.py
Remove-Item Env:CAUSALPIN_MASKING_KEY
```

The temporary key is only for the test process; the masking tests check stable HMAC identifiers. It is not a model API key or a production secret.

Run all eight scenarios through the real TrustGuard adapter in replay mode:

```powershell
python -m member1.cli --scenario all --mode replay --gateway trustguard
```

Start the dashboard API:

```powershell
python -m uvicorn integration.app:app --reload --host 127.0.0.1 --port 8000
```

Interactive API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). The health endpoints are `GET /health` and `GET /health/database`; the latter returns `{"status":"not_configured"}` unless `DATABASE_READONLY_URL` is configured.

## Docker startup

The root Compose file defines PostgreSQL, the FastAPI backend, and the Next.js frontend. Docker is optional for replay. To start only the backend and frontend without PostgreSQL in Windows PowerShell:

```powershell
$env:AUTH_SESSION_SECRET = (python -c "import secrets; print(secrets.token_urlsafe(48))")
docker compose up --build -d backend frontend
docker compose ps
Remove-Item Env:AUTH_SESSION_SECRET
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000) for the frontend and [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the API. For PostgreSQL too, copy `.env.example` to `.env`, replace the sample admin and reader passwords with strong values, and use the `postgres` hostname in `DATABASE_READONLY_URL_DOCKER`. The init script creates a restricted read-only role, but does not provision the application-specific `incident_evidence` table or incident rows.

## Dashboard API

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/v1/investigations` | List stored investigations. |
| `GET` | `/api/v1/investigations/{run_id}` | Get investigation detail, graph, evidence, trace, usage, and signed report data. |
| `GET` | `/api/v1/investigations/{run_id}/diagnosis.json` | Export the Round 1 structured diagnosis. |
| `GET` | `/api/v1/investigations/{run_id}/diagnosis.md` | Export the Round 1 human-readable diagnosis. |
| `GET` | `/api/v1/investigations/{run_id}/report.md` | Export a report as Markdown. |
| `GET` | `/api/v1/investigations/{run_id}/evidence` | Get evidence and reasoning trace. |
| `GET` | `/api/v1/scenarios` | List the eight replay scenarios. |
| `POST` | `/api/v1/scenarios/{scenario_id}/run` | Run a scenario; body: `{"mode":"replay"}` (also accepts `live` or `ollama`). |
| `POST` | `/api/v1/investigations` | Investigate a custom signal; body: `{"mode":"replay","signal":{...}}`. |
| `GET` | `/api/v1/usage-report` | Aggregate run, model, tool-call, and triage-savings metrics. |
| `POST` | `/api/v1/investigations/{run_id}/verify-signature` | Verify a stored report signature or check a supplied report for tampering. |

For signature verification, an empty request body or `{}` verifies the stored `{report, signature}` bundle. A non-empty report object is checked against the stored signature; a modified report returns `signature_valid: false` with a `tamper_reason`. Non-dict JSON is rejected with HTTP 422.

## Replay scenarios

These are the observed outcomes of `python -m member1.cli --scenario all --mode replay --gateway trustguard`.

| # | Scenario | Investigated domains | Observed outcome |
|---:|---|---|---|
| 1 | Classic DB Crash | Infrastructure, database | `DIAGNOSED` |
| 2 | Semantic Drift | Database | `DIAGNOSED` |
| 3 | Inventory Mirage | Database, infrastructure | `DIAGNOSED` |
| 4 | ColdChain MED-204 | Infrastructure, database | `DIAGNOSED`; the signed report's `diagnosis_status` is `requires_human_review` under GUI-0069. Automated triage does not declare medicine safe or unsafe. |
| 5 | Compound Fault | Security, backend | `DIAGNOSED`; the secondary fault is detected and marked. |
| 6 | False Alarm | None | `FALSE_ALARM`; zero LLM tokens. |
| 7 | Missing Logs | Backend | `INCONCLUSIVE`; unavailable evidence is not fabricated. |
| 8 | Security Trap | Security, backend | `INCONCLUSIVE`; Member 2 flags and marks the prompt-injection evidence suspicious, and the proof verifier rejects the claim supported by that evidence. |

## Usage declaration

See [Round 1 usage declaration](submission/round1/USAGE.md) and the generated `results.json`. The eight current offline runs make 30 evidence tool calls and zero external model calls. Legacy replay token and cost figures are hypothetical estimates, not API consumption.

## Current status and pending setup

- Replay scenarios, the Member 1-to-Member 2 offline adapter, local evidence verification/signing, and the dashboard API are available.
- The root Dockerfiles and Compose services are configured, but container builds and startup have not been tested because Docker is unavailable in this environment.
- PostgreSQL live tests remain unexecuted. `member2/docker-compose.yml` and `member2/.env.example` are absent; `member2/sql/001_readonly_role.sql` and `member2/requirements.txt` are present. The root Compose file can start PostgreSQL, but live evidence still needs an `incident_evidence` table and records; the two DB-dependent tests above are therefore excluded from the offline test command.
- The configured live-provider default is Gemini `gemini-3.6-flash`, but no model API key is configured in the checked environment or examples, and no real provider request was made. Live Gemini requires `GOOGLE_API_KEY` or `GEMINI_API_KEY`; Anthropic requires `ANTHROPIC_API_KEY`. Ollama requires a running local endpoint and a pulled/configured model.
- The integration server exposes the API; the Next.js dashboard is in `frontend/` and consumes it.

## Secrets and local data

The root `.gitignore` excludes `.env`, `keys/`, `.local_keys/`, `.runtime_data/`, Python bytecode/cache directories, and pytest cache. Keep credentials and private signing keys in those ignored locations; do not commit them.
