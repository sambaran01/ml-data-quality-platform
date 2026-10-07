# ML Data Quality Gate & Incident Platform

A learning and portfolio project for deciding whether a dataset is safe to use in an ML pipeline. The gate will report PASS, WARN, or BLOCK with an explainable score; failed runs can become incidents.

## Local setup

Use Python 3.12 and an owner-managed virtual environment. Install the project and development tools with `pip install -e ".[dev]"`.

Run the API with `uvicorn app.main:app --app-dir backend --reload` and visit `http://127.0.0.1:8000/health`.

Run checks with `pytest -q` and `ruff check .`. Start the local database with `docker compose up -d db` after copying `.env.example` to `.env`.

The target demo trains a small scikit-learn model on healthy customer data, shows how corrupted data damages its results, and demonstrates the gate blocking that data.
