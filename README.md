# CausalPin

[![CI](https://github.com/gaayathri-devi-07/CausalPin/actions/workflows/ci.yml/badge.svg)](https://github.com/gaayathri-devi-07/CausalPin/actions/workflows/ci.yml)

**Evidence first incident intelligence for data platforms.** CausalPin turns an operational signal into an explainable diagnosis, a scoped remediation recommendation, and a decision package for a human engineer. Its investigator reads source evidence; an independent verifier checks provenance and causal claims before issuing an Ed25519 signed report. The agent never applies a change.

**Live evaluation site:** [causalpin.vercel.app](https://causalpin.vercel.app). Use **Try judge demo** for prepared synthetic observed cases and a practice replay, or create an explorer account to run a scoped replay. The hosted database contains generated operational data and test accounts; no production telemetry or customer records have been connected.

![CausalPin Round 2 console](assets/demo/round2-poster.jpg)

[Round 2 submission](submission/round2/) · [Round 2 presentation](submission/round2/CausalPin-Round2-Presentation.pdf) · [Narrated walkthrough](assets/demo/round2-walkthrough.mp4) · [Round 1 archive](submission/round1/)

## What it does

- Investigates eight reproducible practice incidents or a caller supplied evidence bundle in replay mode, with no external model calls.
- Offers public explorer signup, scoped practice runs, and an optional one-click judge entry for demo deployments.
- Routes signals to nine specialist playbooks, then checks multi fault chains and graph cycles.
- Masks sensitive data, screens prompt injection, maintains a run scoped evidence ledger, and verifies causal claims independently of model output.
- Produces a signed report, inspectable evidence, a causal graph, a reasoning trace, and a usage manifest.
- Builds a `round2.v1` package with a proposed change, evidence citations, risks, validation, rollback, and a terminal human decision.
- Lets reviewers challenge a recommendation by withholding a cited record and previewing which actions lose support, without changing the stored case.
- Investigates actual PostgreSQL telemetry in `observed` mode using a local source correlator, or uses an explicitly configured live model. The operator-controlled data platform is a separate container.

The full workflow is **Observe → Detect → Investigate → Diagnose → Recommend → Human Approval**. Approval records a decision; it never executes a remediation. Practice replay and actual observed data are separate modes. Usage and model disclosures are in the [Round 2 declaration](submission/round2/USAGE.md).

## Architecture

```text
Browser → Caddy HTTPS → Next.js console and authenticated API proxy
                                  ↓ private network
                    FastAPI investigation service
                       ├─ signal triage and nine specialists
                       ├─ TrustGuard evidence and proof verification
                       ├─ signed reports and persistent run store
                       ├─ read only PostgreSQL role for live evidence
                       └─ non-executing recommendation and human approval gate

Independent operator sandbox → real order pipeline → PostgreSQL telemetry
                                              └→ alert webhook → investigator
```

| Directory | Purpose |
| --- | --- |
| `frontend/` | Next.js console, server side sessions, and same origin API proxy |
| `backend/api/` | FastAPI routes, run storage, diagnosis exports |
| `backend/investigation/` | Triage, specialist orchestration, model adapters |
| `backend/verification/` | Evidence gateway, masking, provenance, proof, signing |
| `backend/sandbox/` | Independent, fault-injectable operational data platform |
| `deploy/` | Reverse proxy and deployment guide |
| `submission/round2/` | Approval packages, technical design, usage, and live demo guide |
| `submission/round1/` | Judge facing deck, design, example bundle, and eight generated results |
| `assets/demo/` | Narrated walkthrough and subtitles |

## Run locally

**Full live-data demo with Docker:**

```bash
python -m pip install cryptography==50.0.2
python scripts/init_env.py --domain demo.localhost --admin-email admin@example.com
docker compose -f compose.yaml -f compose.demo.yaml --profile demo up -d --build postgres backend frontend demo_platform
python scripts/demo_platform.py demo
```

Open `http://localhost:3000`. Create an explorer account, use the one-click judge entry, or sign in with the private administrator password in `.env`. The operator script runs a healthy aggregation, injects a controlled configuration fault, runs the pipeline again, and triggers an observed investigation automatically. The investigator only has a read-only PostgreSQL credential. See [the Round 2 guide](submission/round2/README.md) for inputs, outputs, and the approval flow.

**Python and Next.js development:**

Requires Python 3.12+ and Node.js 22+.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

In a second terminal, set local administrator credentials and start the UI:

```powershell
cd frontend
$env:AUTH_ADMIN_EMAIL = 'admin@example.com'
$env:AUTH_ADMIN_PASSWORD = 'replace-with-a-long-local-password'
npm ci
npm run dev
```

Open `http://localhost:3000`. Replay mode needs no database or model key. To regenerate the Round 2 practice packages, run `python -m backend.api.export_round2`. The original Round 1 pack can be regenerated with `powershell -ExecutionPolicy Bypass -File scripts/round1.ps1` on Windows.

## Deploy

The [deployment guide](deploy/README.md) covers the existing Render PostgreSQL and API service with a Vercel frontend. Completed investigations and decisions are stored in PostgreSQL, and signing keys are configured as environment secrets. The [Compose stack](compose.yaml) remains available for local evaluation. Browser traffic uses the same-origin Next.js proxy, and the backend requires a shared server-side token.

The evaluation stack runs on Vercel (`frontend/`) and Render (`causalpin-api` with `causalpin-db`). Follow [the deployment guide](deploy/README.md) to recreate or verify it. The Render Free PostgreSQL instance is temporary; move to a durable database plan before relying on the service for real users.

## Verify

```powershell
$env:CAUSALPIN_MASKING_KEY = 'use-a-local-test-key-at-least-32-characters'
python -m pytest backend/api backend/investigation -q
cd frontend
npm ci
npm run lint
npm run format:check
npm run build
```

The full backend suite also requires PostgreSQL and the `DATABASE_READONLY_URL` and `SANDBOX_DATABASE_URL` test settings. CI provisions these and runs `python -m pytest backend -q`. The application provides `GET /health` for backend readiness and `GET /api/backend/health` for the browser path. See [the Round 2 submission](submission/round2/README.md) for incident bundle format and export endpoints.

## Security and limits

Production API routes require a server held token. The UI uses signed, HTTP only sessions. Public signup creates explorer accounts that can access only their own practice replays; operational investigations remain restricted to configured team accounts. The judge shortcut is enabled only by the demo Compose overlay or an explicit deployment setting, and has the same scoped permissions. The database reader receives `SELECT` privileges only. Reports contain cryptographic signatures; completed cases and approval decisions persist in PostgreSQL, and stable signing keys come from environment secrets. The current deployment is single tenant and intended for a controlled pilot; see [the technical design](submission/round2/DESIGN.md) for limits before wider public use.

## Licence

No project licence has been declared. Third party dependencies retain their own licences.
