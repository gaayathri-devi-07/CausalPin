# Render API and Vercel console

This guide uses an existing Render PostgreSQL database and an existing Render Free web service. Keep the Render service's root directory at the repository root so the backend package and SQL files are available. Use the Python runtime with build command `pip install -r backend/requirements.txt && python -m spacy download en_core_web_sm` and start command `uvicorn backend.api.app:app --host 0.0.0.0 --port $PORT`, or the Docker runtime with `backend/Dockerfile`. Set the health check path to `/health`.

## Migrate the existing database

Install the Python database driver locally once:

```powershell
python -m pip install "psycopg[binary]==3.3.10"
```

From the repository root, run:

```powershell
python scripts/migrate_database.py
```

The script prompts privately for **causalpin-db's External Database URL** from its Render Connect/Info page, then for two new passwords of at least 16 characters. Save those passwords in a password manager: they are needed to build the restricted reader and authentication URLs. The script creates the schema, updates the two restricted roles, and prints each expected table and row count. Run `python scripts/migrate_database.py --verify` for a read-only repeat check. Do not paste database URLs or passwords into a Git commit or issue. The Render API uses the database's **Internal Database URL** for `DATABASE_URL`; Vercel uses an external URL with the `causalpin_auth` login for `AUTH_DATABASE_URL`.

## Render `causalpin-api` environment

| Variable | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `DATABASE_URL` | Render **Internal Database URL** for `causalpin-db`, with its owner credentials |
| `DATABASE_READONLY_URL` | Same internal host/database, with `causalpin_reader` and the reader password supplied to the migration |
| `BACKEND_API_TOKEN` | Random secret of at least 32 characters; same value in Vercel |
| `CAUSALPIN_MASKING_KEY` | Independent random secret of at least 32 characters |
| `CAUSALPIN_SIGNING_PRIVATE_KEY_B64` | Stable private Ed25519 PEM encoded as base64 |
| `CAUSALPIN_SIGNING_PUBLIC_KEY_B64` | Matching public Ed25519 PEM encoded as base64 |
| `CORS_ALLOWED_ORIGINS` | Exact Vercel HTTPS origin, e.g. `https://your-project.vercel.app`; comma-separated if more than one |
| `LLM_PROVIDER`, `LLM_MODEL`, `GEMINI_API_KEY` | Optional for model-backed `live` mode. Replay and structured `observed` mode need no provider key. |

Generate a matching key pair with `python scripts/generate_signing_keys.py` after installing `backend/requirements.txt`. The script saves both values in ignored `.env.signing`; copy them to Render secret environment variables and retain the private value securely for future verification. Do not rotate the pair casually: old signed reports need the original public key. `GOOGLE_API_KEY` is also accepted instead of `GEMINI_API_KEY`.

## Vercel frontend environment

| Variable | Value |
| --- | --- |
| `BACKEND_INTERNAL_URL` | Public HTTPS URL of `causalpin-api`; despite the name, the Vercel server reaches Render over HTTPS |
| `BACKEND_API_TOKEN` | Same secret as Render |
| `AUTH_DATABASE_URL` | Render **External Database URL** with `causalpin_auth` and its password, URL encoded where needed |
| `AUTH_SESSION_SECRET` | Independent random secret of at least 32 characters |
| `AUTH_ADMIN_EMAIL`, `AUTH_ADMIN_PASSWORD` | Private commander login |
| `AUTH_JUDGE_DEMO_ENABLED` | `true` only while public judge access is desired |
| `AUTH_JUDGE_EMAIL`, `AUTH_JUDGE_PASSWORD` | Dedicated judge explorer login, separate from the admin |

Set the Vercel project root to `frontend`. The Next.js server proxies browser requests to Render, so the API token and database URLs remain server-side. Do not prefix these secrets with `NEXT_PUBLIC_`. If the judge shortcut is enabled, any visitor can enter its shared practice account.

## Persistence and verification

The API stores completed investigations and terminal approval decisions in PostgreSQL. Its evidence ledger uses temporary scratch files only while a run executes; it is removed after the database commit. Ed25519 keys come from environment variables, so Render Free restarts do not change the signing identity. `auth_practice_runs` stores account-to-case links. Judge entry checks linked cases and removes stale links before creating a replacement case.

After the Vercel page and Render API are live, run:

```powershell
python scripts/smoke_web.py https://YOUR-VERCEL-DOMAIN --exercise --judge
```

Render Free services can spin down and have limited memory; the Free PostgreSQL plan has limited capacity and expires after its trial period. Treat this as a temporary evaluation deployment, not an always-on public service. See [Render Free limitations](https://render.com/docs/free).
