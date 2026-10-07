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
