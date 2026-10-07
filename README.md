# ML Data Quality Gate & Incident Platform

A learning and portfolio project for deciding whether a dataset is safe to use in an ML pipeline. The gate will report PASS, WARN, or BLOCK with an explainable score; failed runs can become incidents.

## Local setup

Use Python 3.12 and an owner-managed virtual environment. After dependency changes, install the project and development tools with `pip install -e ".[dev]"`, then regenerate the pinned `requirements.txt` from `pyproject.toml`.

PostgreSQL runs natively on `localhost:5432`; `.env` supplies `DATABASE_URL` for the API and `TEST_DATABASE_URL` for integration tests. Apply the schema to the development database, then start the API:

```powershell
python -m alembic upgrade head
uvicorn app.main:app --app-dir backend --reload --env-file .env
```

Visit `http://127.0.0.1:8000/health`. Integration tests are restricted to `datagate_test`.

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

## Core quality gate demo

Generate the deterministic customer fixtures with `python datasets/generate.py`. The seven CSVs are written to `datasets/fixtures/`.

Run the gate on healthy data with `dq check --data datasets/fixtures/normal.csv --contract contracts/customer_data.yaml`. The corrupted fixture is blocked with a nonzero exit code:

```powershell
dq check --data datasets/fixtures/corrupted.csv --contract contracts/customer_data.yaml
```

Run `python examples/ml_pipeline/run_demo.py` to compare the healthy and corrupted training metrics and see the gate stop the protected training path.

Run `python examples/drift_detection/run_demo.py` to compare the normal fixture with itself and with the distribution-shift fixture, including PSI, KS, Jensen-Shannon divergence, and the gate score.

The target demo trains a small scikit-learn model on healthy customer data, shows how corrupted data damages its results, and demonstrates the gate blocking that data.
