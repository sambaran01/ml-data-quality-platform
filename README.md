# ML Data Quality Gate & Incident Platform

A learning and portfolio project for deciding whether a dataset is safe to use in an ML pipeline. The gate will report PASS, WARN, or BLOCK with an explainable score; failed runs can become incidents.

## Local setup

Use Python 3.12 and an owner-managed virtual environment. After dependency changes, install the project and development tools with `pip install -e ".[dev]"`, then regenerate the pinned `requirements.txt` from `pyproject.toml`.

PostgreSQL runs natively on `localhost:5432`; `.env` supplies `DATABASE_URL` for the API and `TEST_DATABASE_URL` for integration tests. Apply the schema to the development database, then start the API:

```powershell
python -m alembic upgrade head
uvicorn app.main:app --app-dir backend --reload --env-file .env
```

Visit `http://127.0.0.1:8000/health`. Integration tests are restricted to `datagate_test`. Set a random 32+ character `JWT_SECRET_KEY` in `.env`, run `python -m alembic upgrade head`, then bootstrap an admin with `python scripts/create_admin.py demo-admin`. The frontend login screen and protected demo seeder use that account; set `DATAGATE_USERNAME` and `DATAGATE_PASSWORD` before running the seeder. Create additional roles with `python scripts/create_admin.py analyst --role Viewer` (the command prompts securely for the password).

Run the outbox worker in a second terminal with `python -m app.workers.worker`; it polls for failed quality-run events, creates incidents, retries transient failures, and dead-letters exhausted events.

The worker always logs incident notifications. To also post to Slack, set `SLACK_WEBHOOK_URL` in the ignored `.env`; Slack delivery is disabled when it is unset, and delivery errors go through the outbox retry policy.

To see the full incident path, run the API and worker in separate terminals, then run `python examples/incidents/run_demo.py`. The script submits a range-violating dataset, receives a BLOCK decision, and waits for the worker-created incident.

Create a dataset, upload CSV bytes, submit a YAML contract, and request a gate result:

```powershell
$base = "http://127.0.0.1:8000"
$dataset = Invoke-RestMethod -Method Post -Uri "$base/datasets" -ContentType "application/json" -Body (@{ name = "customers" } | ConvertTo-Json)
$version = Invoke-RestMethod -Method Post -Uri "$base/datasets/$($dataset.id)/versions" -ContentType "text/csv" -InFile "datasets/fixtures/normal.csv"
$contract = Invoke-RestMethod -Method Post -Uri "$base/contracts" -ContentType "application/yaml" -InFile "contracts/customer_data.yaml"
$gate = Invoke-RestMethod -Method Post -Uri "$base/pipeline/quality-gate" -ContentType "application/json" -Body (@{ dataset_version_id = $version.id; contract_name = $contract.name } | ConvertTo-Json)
Invoke-RestMethod -Uri "$base/quality-runs/$($gate.run_id)"
```

Run checks with `pytest -q` and `ruff check .`.

## Docker Compose

Docker Desktop starts an isolated Postgres container for this stack. It does not publish port 5432, so native development Postgres remains untouched. Compose services receive an explicit internal `db:5432` URL and do not inherit the host `.env` database URLs.

From the repository root, start the API, worker, database, migration job, and static frontend together:

```powershell
docker compose up --build
```

Open `http://localhost:5173`; API health is at `http://localhost:8000/health`. To seed the isolated container database, run this from another terminal:

```powershell
docker compose exec api python examples/dashboard/seed_demo.py
```

Stop the default stack with `docker compose down`. Named data volumes remain for the next run; add `-v` only when intentionally deleting local container data. Prometheus and Grafana are opt-in with `docker compose --profile monitoring up --build`; Prometheus is at `http://localhost:9090` and Grafana at `http://localhost:3000` (local demo login `admin` / `admin`). The provisioned **DataGate Operations** dashboard shows API request rate and p95 latency, quality decisions and blocked runs, queue depth, worker processing time, and open incidents. Seed a run before inspecting the dashboard. To stop a profile-enabled stack, use `docker compose --profile monitoring down`.

## Core quality gate demo

Generate the deterministic customer fixtures with `python datasets/generate.py`. The seven CSVs are written to `datasets/fixtures/`.

Run the gate on healthy data with `dq check --data datasets/fixtures/normal.csv --contract contracts/customer_data.yaml`. The corrupted fixture is blocked with a nonzero exit code:

```powershell
dq check --data datasets/fixtures/corrupted.csv --contract contracts/customer_data.yaml
```

Run `python examples/ml_pipeline/run_demo.py` to compare the healthy and corrupted training metrics and see the gate stop the protected training path.

Run `python examples/drift_detection/run_demo.py` to compare the normal fixture with itself and with the distribution-shift fixture, including PSI, KS, Jensen-Shannon divergence, and the gate score.

The target demo trains a small scikit-learn model on healthy customer data, shows how corrupted data damages its results, and demonstrates the gate blocking that data.

## Quality engine benchmark

Run `python scripts/benchmark_quality.py` to benchmark the in-memory pandas quality engine at 10K, 100K, and 1M rows. Each size runs in a fresh subprocess on deterministic four-column data. Latency covers the eight configured checks plus scoring, but excludes Python startup, input generation, CSV I/O, drift comparison, and persistence. Peak RSS includes the resident input frame and Python process baseline; per-check timings are sampled separately to name the slowest check.

Measured on the repository owner's Windows development environment (Python 3.12; fixed seed 2026):

| Rows | Latency (s) | Rows/sec | Peak RSS (MiB) | Decision | Slowest check* |
|---:|---:|---:|---:|:---|:---|
| 10,000 | 0.010 | 979,336 | 88.4 | PASS | type |
| 100,000 | 0.064 | 1,558,863 | 95.6 | PASS | type |
| 1,000,000 | 0.609 | 1,640,713 | 193.6 | PASS | duplicates |

The million-row per-check profile identifies duplicate-row detection as the bottleneck; at 100K, short check timings can reorder between runs. Total latency scales close to linearly from 100K to 1M, with peak RSS below 200 MiB at 1M rows. These are a local baseline, not a cross-machine performance guarantee.

## AWS dev deployment

Terraform provisions the optional AWS dev stack. It uses OIDC for the manually dispatched ECR build and protected deployment job; see [the AWS release guide](docs/cloud-deploy.md) for GitHub settings and [the demo guide](docs/DEMO.md#aws-dev-infrastructure) for bootstrap, cost estimates, and teardown. The default always-on stack is estimated at roughly $95-$110/month in us-east-1, above the project's $50 budget, so deploy for a short demo window and destroy it afterward.
