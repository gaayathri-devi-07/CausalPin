# CausalPin

[![CI](https://github.com/gaayathri-devi-07/CausalPin/actions/workflows/ci.yml/badge.svg)](https://github.com/gaayathri-devi-07/CausalPin/actions/workflows/ci.yml)

**Evidence first incident intelligence for data platforms.** CausalPin turns an operational signal into an explainable, source backed diagnosis. Its investigator proposes a causal chain; an independent verifier checks ownership, timestamps, provenance, and evidence before issuing an Ed25519 signed report.

![CausalPin console](assets/demo/poster.jpg)

[Watch the 4:30 walkthrough](assets/demo/walkthrough.mp4) · [Subtitles](assets/demo/walkthrough.srt) · [Round 1 submission](submission/round1/)

## What it does

- Investigates eight reproducible practice incidents or a caller supplied evidence bundle in replay mode, with no external model calls.
- Routes signals to nine specialist playbooks, then checks multi fault chains and graph cycles.
- Masks sensitive data, screens prompt injection, maintains a run scoped evidence ledger, and verifies causal claims independently of model output.
- Produces a signed report, inspectable evidence, a causal graph, a reasoning trace, and a usage manifest.
- Supports explicit live investigation through a restricted PostgreSQL reader and a configured model. Replay does not silently fall back to live mode.

Round 1 is **read only diagnosis**. It does not execute remediation. Replay cost and token estimates are disclosed separately from actual provider usage in [the submission declaration](submission/round1/USAGE.md).

## Architecture

```text
Browser → Caddy HTTPS → Next.js console and authenticated API proxy
                                  ↓ private network
                    FastAPI investigation service
                       ├─ signal triage and nine specialists
                       ├─ TrustGuard evidence and proof verification
                       ├─ signed reports and persistent run store
                       └─ read only PostgreSQL role for live evidence
```

| Directory | Purpose |
| --- | --- |
| `frontend/` | Next.js console, server side sessions, and same origin API proxy |
| `backend/api/` | FastAPI routes, run storage, diagnosis exports |
| `backend/investigation/` | Triage, specialist orchestration, model adapters |
| `backend/verification/` | Evidence gateway, masking, provenance, proof, signing |
| `deploy/` | Reverse proxy and deployment guide |
| `submission/round1/` | Judge facing deck, design, example bundle, and eight generated results |
| `assets/demo/` | Narrated walkthrough and subtitles |

## Run locally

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

Open `http://localhost:3000`. The backend health endpoint is public for readiness checks; investigation endpoints are available through the signed in console. Replay mode needs no database or model key. To generate the full judge pack on Windows, run `powershell -ExecutionPolicy Bypass -File scripts/round1.ps1` from the repository root.

## Deploy

The production stack is defined in [compose.yaml](compose.yaml): PostgreSQL, a private FastAPI service, a private Next.js service, and Caddy as the only public service. Run storage and signing keys use persistent volumes. Browser traffic uses the same origin proxy, and the backend requires an internal token. Production accounts and secrets come from an ignored `.env` file.

Follow [the deployment guide](deploy/README.md) for an Oracle Always Free VM or another Linux host with Docker Compose. A hostname and a VM are needed for a public HTTPS deployment. The repository itself does not include a live host.

## Verify

```powershell
$env:CAUSALPIN_MASKING_KEY = 'use-a-local-test-key-at-least-32-characters'
python -m pytest backend -q
cd frontend
npm ci
npm run lint
npm run build
```

The application also provides `GET /health` for backend readiness and `GET /api/backend/health` for the browser path. See [the submission pack](submission/round1/README.md) for incident bundle format and export endpoints.

## Security and limits

Production API routes require a server held token. The UI uses signed, HTTP only sessions and configured accounts; there are no demo passwords or public signup. The database reader receives `SELECT` on evidence tables only. Reports contain cryptographic signatures, while evidence and run state remain on persistent volumes. The replay fixtures demonstrate the workflow; live model and database behavior depends on real source data and provider credentials.

## Licence

No project licence has been declared. Third party dependencies retain their own licences.
