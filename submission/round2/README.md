# Round 2 submission

CausalPin extends the Round 1 diagnosis with evidence-grounded remediation advice and a terminal human decision gate. The agent never applies a change. The [problem statement](https://drive.google.com/file/d/1zMcrrlJPmnJHIwrPxnXK0j-un_eGJeUq/view) and the December 2026 FAQ define this boundary.

## Deliverables

| Item | Location |
| --- | --- |
| Working source and setup | Repository root [`README.md`](../../README.md), `compose.yaml`, `compose.demo.yaml` |
| Round 2 approval packages | [`generated/`](generated/) — JSON and Markdown for eight practice incidents |
| Investigation traces | `generated/scenario-*-trace.jsonl` |
| Live operational data platform | [`backend/sandbox/`](../../backend/sandbox/) and [`scripts/demo_platform.py`](../../scripts/demo_platform.py) |
| Technical design | [`DESIGN.md`](DESIGN.md) and `technical-design.pdf` (maximum four pages) |
| Evaluator presentation | [`CausalPin-Round2-Presentation.pdf`](CausalPin-Round2-Presentation.pdf) |
| Usage declaration | [`USAGE.md`](USAGE.md) |
| Narrated Round 2 walkthrough | [`assets/demo/round2-walkthrough.mp4`](../../assets/demo/round2-walkthrough.mp4) (4 minutes 56 seconds), with Indian English narration, scene captions, embedded subtitles, separate [`SRT`](../../assets/demo/round2-walkthrough.srt), and the [`narration script`](../../assets/demo/round2-narration-script.md) |

## Reproduce the live Round 2 path

Requires Docker Engine, Compose, Python 3.12+, and a machine with enough memory for the backend language and NLP packages. From the repository root:

Install the small local key-generation dependency once with `python -m pip install cryptography==50.0.2` before creating a new `.env`.

```bash
python scripts/init_env.py --domain demo.localhost --admin-email admin@example.com
docker compose -f compose.yaml -f compose.demo.yaml --profile demo up -d --build postgres backend frontend demo_platform
python scripts/demo_platform.py demo
```

If `.env` already exists, the secret generator leaves it untouched. Ensure it contains `SANDBOX_OPERATOR_TOKEN` of at least 32 characters. Open `http://localhost:3000`, sign in with the administrator values in the private `.env`, and open the newest investigation. The healthy order aggregation runs first. The operator then changes the pipeline's source-column configuration; the next real PostgreSQL query fails, the separate platform records timestamped operational events, and its alert starts an observed investigation automatically. CausalPin queries only through `causalpin_reader`, correlates the same trace across a declared dependency, and produces a non-applied recommendation with cited evidence.

To regenerate the eight practice packages without Docker, install `backend/requirements-dev.txt` and run `python -m backend.api.export_round2`. Practice replay is intentionally separate from the observed live path. `GET /api/v1/investigations/{run_id}/approval.json` and `.md` return the package. `POST /api/v1/investigations/{run_id}/approval/decision` accepts `approve`, `reject`, or `request_more_investigation` from an authorized reviewer via the signed-in console. Each decision is recorded once. Approval never triggers a commit, deployment, database write to the investigated platform, or remediation execution.

## Bring your own evidence

The dashboard imports a JSON incident bundle with `service`, `metric`, `symptom`, and an `evidence` array. Each record supplies `tool`, timezone-aware `event_time`, `source_ref`, and `content`. The investigator retrieves records through approved tool names; absent evidence leads to an inconclusive result. The `observed` mode reads timestamped records in PostgreSQL `incident_evidence`. To support local correlation without an external model, each record's `content` may be JSON with `component`, `event`, `state`, `depends_on`, and `correlation_id`. A causal link requires two distinct records with the same trace ID, increasing timestamps, and a declared dependency. Plain-text source events can instead be analysed by a separately configured live model, subject to the same verification boundary. The source schema and read-only role are in `backend/verification/sql/`.

The operator's fault injection is a separate sandbox service and is never callable through the investigation API. Source records are generated from executed work, rather than an answer field or a practice incident identifier.

## Hosted synthetic observed dataset

The public evaluation site includes a reproducible synthetic dataset built by [`scripts/seed_synthetic_data.py`](../../scripts/seed_synthetic_data.py): 2,400 generated orders across five regions and 14 days, 15 timestamped source events, and four correlated incident signals. The schema-drift case records the SQLSTATE from an aggregation query actually executed against the generated orders. Carrier throttling and cold-chain telemetry are simulated source events with generated operational metrics. The fourth case has deliberately incomplete telemetry and must remain inconclusive. Every source event and signal carries `data_origin: synthetic`; the UI displays that provenance. None of these records are FedEx or customer data.

The script is idempotent for its versioned source references and never overwrites a different order set. It requires the PostgreSQL owner connection in `DATABASE_URL`. To seed only the source tables, run `python scripts/seed_synthetic_data.py --apply`. To also submit the four signals through the deployed observed-mode API and link their signed cases to the configured judge explorer, set `BACKEND_INTERNAL_URL`, `BACKEND_API_TOKEN`, and run `python scripts/seed_synthetic_data.py --apply --publish --judge-email judge@causalpin.demo`. Secrets must stay outside the repository. The investigator reads those records through `causalpin_reader`, which has `SELECT` permissions only.
