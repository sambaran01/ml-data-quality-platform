# Learning Log

## Slice 0.1: Project skeleton
- **What it does:** Defines the Python package, expected folders, and development tools.
- **Why this design:** `pyproject.toml` is the dependency and tool configuration source; separate requirements files would duplicate it.
- **Key idea:** Editable installation discovers the app package under `backend/` while keeping tests importable from that root.
- **Verify:** `python -m pip install -e ".[dev]"` then `pytest -q`.

## Slice 0.2: Health endpoint
- **What it does:** Exposes a minimal readiness response at `/health`.
- **Why this design:** A direct route is enough for this foundation; a database-aware readiness check belongs with persistence.
- **Key idea:** HTTPX's FastAPI test client exercises the route through ASGI without starting a server.
- **Verify:** `pytest backend/tests/unit -q`.

## Slice 0.3: Local database
- **What it does:** Starts one small Postgres service with persistent local storage and a health check.
- **Why this design:** A single Alpine-based database keeps the local stack small; credentials come from ignored `.env` configuration.
- **Key idea:** Compose substitutes `${NAME:-default}` and `$$` defers variable expansion into the container.
- **Verify:** Copy `.env.example` to `.env`, then run `docker compose config`.

## Slice 0.4: Continuous integration
- **What it does:** Runs Ruff and pytest on pushes and pull requests with Python 3.12.
- **Why this design:** GitHub-hosted Actions avoids local runner setup; `act` remains an optional local check.
- **Key idea:** CI installs the same editable package and dev extras documented for local work.
- **Verify:** `ruff check .` and `pytest -q`.
