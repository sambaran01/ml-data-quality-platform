# ML Data Quality Gate & Incident Platform

A learning and portfolio project for deciding whether a dataset is safe to use in an ML pipeline. The gate will report PASS, WARN, or BLOCK with an explainable score; failed runs can become incidents.

## Local setup

Use Python 3.12 and an owner-managed virtual environment. After dependency changes, install the project and development tools with `pip install -e ".[dev]"`, then regenerate the pinned `requirements.txt` from `pyproject.toml`.

Run the API with `uvicorn app.main:app --app-dir backend --reload` and visit `http://127.0.0.1:8000/health`.

Run checks with `pytest -q` and `ruff check .`.

## Core quality gate demo

Generate the deterministic customer fixtures with `python datasets/generate.py`. The seven CSVs are written to `datasets/fixtures/`.

Run the gate on healthy data with `dq check --data datasets/fixtures/normal.csv --contract contracts/customer_data.yaml`. The corrupted fixture is blocked with a nonzero exit code:

```powershell
dq check --data datasets/fixtures/corrupted.csv --contract contracts/customer_data.yaml
```

Run `python examples/ml_pipeline/run_demo.py` to compare the healthy and corrupted training metrics and see the gate stop the protected training path.

The target demo trains a small scikit-learn model on healthy customer data, shows how corrupted data damages its results, and demonstrates the gate blocking that data.
