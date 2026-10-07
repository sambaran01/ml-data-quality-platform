# Demo scenario (target for fixtures and the final demo)

Dataset: customer_data (columns: age, income, country, plus a binary target used by the demo model)

v1 (healthy): age 18-80, income nulls ~2%, country in {US, UK, IN}. Expected score ~97, status HEALTHY.

v2 (corrupted):
- income null rate 2% -> 46%
- age range 18-80 -> 18-500
- country mostly "unknown"
- noticeable distribution shift in numeric columns
Expected: Missingness CRITICAL, Range CRITICAL, Categorical WARN, Drift CRITICAL; score ~38; gate returns BLOCK.

v3 (fixed): back to healthy ranges; run passes; incident resolved.

ML demo (examples/ml_pipeline): train a scikit-learn model on v1 and record its metric. Retrain/evaluate on v2 without the gate to show the metric drop. With the gate, v2 is blocked and the model never trains on it.

## Incident event demo

Apply the current schema, then start the API and worker in separate terminals:

```powershell
python -m alembic upgrade head
uvicorn app.main:app --app-dir backend --reload --env-file .env
python -m app.workers.worker
```

With both processes running, execute `python examples/incidents/run_demo.py`. It registers a uniquely named dataset and contract, submits a range violation, receives BLOCK, and waits up to 30 seconds for the worker to create an incident. The records remain in the local database so they can be inspected at `GET /incidents`.

## Dashboard demo: healthy, corrupted, fixed

Set a 32-character `JWT_SECRET_KEY` in `.env`, apply migrations, create an operator account, then run the API and worker in separate PowerShell terminals from the repository root:

```powershell
python -m alembic upgrade head
python scripts/create_admin.py demo-admin
uvicorn app.main:app --app-dir backend --reload --env-file .env
python -m app.workers.worker
```

Load the three customer-data versions from a third terminal. Set `DATAGATE_USERNAME` and `DATAGATE_PASSWORD` to the operator account credentials before running the seeder. It logs in, registers its own dataset and versioned contract, submits `normal.csv`, `corrupted.csv`, then `normal.csv` again as v1/v2/v3. It waits for the worker to persist incidents from the BLOCK, then resolves them with an audited v3 transition.

```powershell
python examples/dashboard/seed_demo.py
```

Start the dashboard in another terminal and open `http://localhost:5173`:

```powershell
cd frontend
npm run dev
```

The overview, dataset detail, incident history, and contract source can all be opened from the left navigation and linked rows. Seeded records are retained in the local database; rerunning the seeder creates another uniquely named demo dataset.

## Container stack

With Docker Desktop running, `docker compose up --build` starts the isolated Postgres, migration job, API, worker, and frontend. The container database does not publish host port 5432 and does not read the host `.env` database URLs. Bootstrap an admin with `docker compose exec api python scripts/create_admin.py demo-admin`, then sign in at `http://localhost:5173`. To load data, pass the same account credentials to `docker compose exec -e DATAGATE_USERNAME=demo-admin -e DATAGATE_PASSWORD=... api python examples/dashboard/seed_demo.py`. Stop the stack with `docker compose down`. Add `--profile monitoring` to include Prometheus and Grafana.
