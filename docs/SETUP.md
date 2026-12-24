# CausalPin setup and startup

This guide covers a fresh Windows PowerShell setup, local startup, Docker
Compose startup, tests, and common troubleshooting.

## Prerequisites

- Windows 10 or 11 with PowerShell
- Git
- Python 3.12 (Python 3.12.10 is known to work)
- Node.js 20 or newer and npm
- Docker Desktop with the Docker Compose v2 plugin, if using Docker

The repository uses a Python virtual environment and a separate frontend
dependency tree. Do not reuse a Python 3.13 virtual environment for the
Python 3.12 setup.

## Fresh clone

Run these commands from the folder where you want the project:

```powershell
git clone https://github.com/gaayathri-devi-07/CausalPin.git
Set-Location CausalPin
git switch member3-work-backup
```

Use `member3-work-backup` for Member 3 work. Do not switch to or push directly
to `main`.

## Python backend setup

From the repository root:

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

The spaCy model is required for the evidence masking and scenario pipeline.
The existing `.venv312` environment can be reused; do not delete or recreate
it unless a maintainer explicitly asks.

## Frontend setup

From the repository root:

```powershell
Set-Location frontend
npm ci
Set-Location ..
```

## Environment configuration

Copy the example file from the repository root:

```powershell
Copy-Item .env.example .env
```

Open `.env` in VS Code and replace every `CHANGE_ME_*` value with a local
value. Never commit `.env`, passwords, API keys, tokens, or private signing
keys.

Important variables:

- `POSTGRES_DB`: PostgreSQL database name.
- `POSTGRES_USER`: PostgreSQL application/admin account.
- `POSTGRES_PASSWORD`: PostgreSQL application/admin password.
- `POSTGRES_READER_PASSWORD`: password for the dedicated read-only account.
- `DATABASE_READONLY_URL`: backend read-only PostgreSQL URL. The backend
  requires this name, not `DATABASE_URL`.
- `NEXT_PUBLIC_API_BASE_URL`: browser-visible FastAPI URL.
- `AUTH_SESSION_SECRET`: required by the Next.js production auth routes.
- `EVIDENCE_HASH_ALGORITHM` and `SIGNING_ALGORITHM`: evidence and signing
  algorithms.

Replay scenarios do not require PostgreSQL. `DATABASE_READONLY_URL` is only
needed when database-backed functionality is used.

## Start locally

Start the backend from the repository root:

```powershell
.\.venv312\Scripts\Activate.ps1
$env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:8000"
python -m uvicorn integration.app:app --reload --host 127.0.0.1 --port 8000
```

In a second PowerShell window, start the frontend:

```powershell
Set-Location 'C:\Users\Dell\OneDrive\Desktop\CausalPin\frontend'
$env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:8000"
npm run dev
```

Replace the example path with the actual repository path on your computer.

Access:

- Frontend: <http://127.0.0.1:3000>
- Backend: <http://127.0.0.1:8000>
- Interactive API docs: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health>

Stop each local process with `Ctrl+C`.

## Start with Docker Compose

Create `.env` as described above, then run from the repository root:

```powershell
docker compose up --build --wait
```

This builds and starts PostgreSQL, FastAPI, and Next.js. The `--wait` option
waits for the configured health checks.

Access:

- Frontend: <http://127.0.0.1:3000>
- Backend: <http://127.0.0.1:8000>
- API docs: <http://127.0.0.1:8000/docs>

Stop the services:

```powershell
docker compose down
```

To remove the named database/runtime volumes as well, use:

```powershell
docker compose down -v
```

The `-v` form deletes persistent local data and should only be used when that
deletion is intended.

## Tests

Run frontend checks:

```powershell
Set-Location frontend
npm run lint
npm run build
Set-Location ..
```

Run the safe Member 1 tests:

```powershell
.\.venv312\Scripts\python.exe -m pytest member1/tests -q
```

Run the signature and report-model tests that do not require spaCy/Thinc:

```powershell
.\.venv312\Scripts\python.exe -m pytest `
  member2/tests/test_signatures.py `
  member2/tests/test_report_models.py `
  member2/tests/test_proof_models.py `
  member2/tests/test_evidence_hashing.py `
  member2/tests/test_provenance.py `
  member2/tests/test_provenance_ledger.py `
  member2/tests/test_sql_validator.py -q
```

Run the integration test only in an environment where spaCy/Thinc can load:

```powershell
.\.venv312\Scripts\python.exe -m pytest integration/tests/test_end_to_end.py -q
```

## Windows Application Control and spaCy/Thinc

On some Windows systems, Application Control blocks
`thinc\backends\numpy_ops.cp312-win_amd64.pyd`. The error is:

```text
An Application Control policy has blocked this file.
```

Do not disable Windows security, weaken Application Control, or bypass the
policy. This repository cannot safely fix that restriction.

Use the independent tests above while the restriction is present. For full
scenario replay, use an approved environment where the package can load,
such as a maintainer-approved Windows policy, a controlled Linux environment,
or Docker. Ask an administrator to review the policy if full local execution
is required.

## Troubleshooting

### `docker compose config` says a variable is missing

Ensure `.env` exists and contains the required values. For a syntax-only
check, use the example file:

```powershell
docker compose --env-file .env.example config
```

The example contains placeholder values and is not suitable for a real
database runtime.

### `docker compose up` reports a password or role error

Replace all `CHANGE_ME_*` values in `.env`. PostgreSQL initialization requires
a strong `POSTGRES_READER_PASSWORD`. Use a unique local value; do not commit
it.

### Frontend shows "Backend API offline"

Confirm FastAPI is running on port 8000 and that
`NEXT_PUBLIC_API_BASE_URL` points to `http://127.0.0.1:8000`. Then use the
Retry button or reload the page.

### Backend reports `DATABASE_READONLY_URL` is missing

Replay mode does not require it. For database-backed use, set
`DATABASE_READONLY_URL` to the dedicated read-only PostgreSQL URL.

### PowerShell cannot activate `.venv312`

If script execution is blocked, use the virtual environment's Python directly:

```powershell
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe -m uvicorn integration.app:app --host 127.0.0.1 --port 8000
```

Do not change Windows security policy to bypass this.

### `npm ci` or `npm run build` fails

Confirm Node.js 20 or newer is installed:

```powershell
node --version
npm --version
```

Then remove only generated dependencies and reinstall:

```powershell
Set-Location frontend
Remove-Item -Recurse -Force node_modules
npm ci
```
