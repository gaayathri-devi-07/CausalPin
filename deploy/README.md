# Production deployment

The production stack runs behind Caddy HTTPS on a Linux VM. Docker Compose starts PostgreSQL, FastAPI, Next.js, and Caddy on one private network; only ports 80 and 443 are published. PostgreSQL data, investigation runs, signing keys, and Caddy certificates use named volumes.

## Cost free host

An Oracle Cloud Always Free Ampere A1 VM can host this stack within its [published monthly compute and memory allowance](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm). Availability depends on regional capacity and account eligibility. Keep the VM and boot volume within Always Free limits, and review the cloud console before creating resources. The same Compose setup works on any Linux VM with enough RAM and disk. A DNS hostname is required for automatic HTTPS; a DNS provider's free subdomain is sufficient if it points to the VM.

## Provision

1. Create an Ubuntu ARM64 VM with 2 OCPU, 8 GB RAM, and a 50 GB boot volume. Add your SSH public key. Reserve a public IP.
2. In the cloud network rules, permit inbound TCP 22 from your own IP and TCP 80/443 from the internet. Enable the same ports in the VM firewall.
3. Create a DNS `A` record for your chosen hostname pointing to the VM IP. Wait until the record resolves.
4. Install Docker Engine and the Compose plugin using the [current official Docker instructions for Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Add your user to the `docker` group or run the commands with `sudo`.
5. Clone this repository onto the VM and generate a private environment file:

```bash
git clone https://github.com/gaayathri-devi-07/CausalPin.git
cd CausalPin
python3 scripts/init_env.py --domain causalpin.example.com --admin-email you@example.com
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

The script refuses to overwrite an existing `.env`. Record `AUTH_ADMIN_PASSWORD` from that file in a password manager, then restrict the file to the deployment account. Use `docker compose logs --tail=100 backend frontend caddy` to inspect startup. Open `https://<your-domain>` and sign in with `AUTH_ADMIN_EMAIL` and `AUTH_ADMIN_PASSWORD`. `https://<your-domain>/api/backend/health` should respond successfully.

The generated `.env` also contains a dedicated PostgreSQL auth password and a judge account. Public signup stores password hashes in PostgreSQL; the frontend database role can access only its account and practice-run tables. One-click judge entry is disabled in the production Compose profile. To enable it for a public hackathon demo, set `AUTH_JUDGE_DEMO_ENABLED=true` in `.env`; any visitor can then enter the scoped practice workspace.

## Operation

```bash
git pull --ff-only
docker compose up -d --build
docker compose ps
docker compose logs --tail=100
```

Back up the `.env` file and the `postgres_data`, `run_data`, and `signing_keys` volumes together. The signing key volume is needed to verify historic reports. Avoid `docker compose down -v` because it deletes those volumes. To rotate an account password or token, edit `.env` and recreate the affected services with `docker compose up -d --force-recreate`. If PostgreSQL was previously initialized, changing the reader password in `.env` also requires changing the database role password; initialization SQL runs only on a new database volume.

For an existing database volume, add `POSTGRES_AUTH_PASSWORD`, `AUTH_JUDGE_EMAIL`, and `AUTH_JUDGE_PASSWORD` to the private `.env`, recreate PostgreSQL, and apply the new auth schema once:

```bash
docker compose up -d postgres
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U causalpin_app -d causalpin -f /docker-entrypoint-initdb.d/002_auth_accounts.sql
docker compose up -d --build
```

## Live evidence

Replay works immediately after startup. The `observed` mode reads structured, timestamped incident records from `public.incident_evidence` without an external model. The optional `live` mode accepts less structured records when `LLM_MODEL` and a matching provider API key are configured. Both modes use the `causalpin_reader` account, created on first database initialization with `SELECT` privileges only. The application does not seed real incident data or make a provider request in replay mode. The operator-controlled demo platform is enabled only with the `demo` Compose profile; it is excluded from the production startup command above.

## Local operational demo

On a fresh checkout, generate `.env` with `scripts/init_env.py`, then run:

```bash
docker compose -f compose.yaml -f compose.demo.yaml --profile demo up -d --build postgres backend frontend demo_platform
python scripts/demo_platform.py demo
```

Open `http://localhost:3000`. The script runs a healthy order aggregation, introduces a configuration fault through a separate operator credential, executes a failing PostgreSQL query, and starts an observed investigation from its telemetry. For an existing `.env`, add a fresh random `SANDBOX_OPERATOR_TOKEN` of at least 32 characters. The demo platform is bound to localhost and is not part of the internet-facing production profile.

## Deployment check

The stack is ready when all four services are healthy, the HTTPS login page loads, and a signed in user can run practice scenario 1 and open its evidence and report. The user facing API is routed through Next.js. Direct access to FastAPI and PostgreSQL is intentionally unavailable from outside the Compose network.

Run the public endpoint check from your laptop after deployment:

```bash
python scripts/smoke_web.py https://causalpin.example.com --exercise
```

`--exercise` creates a throwaway explorer account and one signed practice run. Add `--judge` when the judge shortcut is enabled. Without either flag, the check only reads health and auth capability endpoints.
