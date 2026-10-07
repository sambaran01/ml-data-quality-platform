# AGENTS.md

Guidance for coding agents (Codex) working in this repository. Read this file and `docs/STATE.md` before doing anything.

## Project

**ML Data Quality Gate & Incident Platform.** A pipeline asks "is this dataset safe to consume?" and gets PASS / WARN / BLOCK with an explainable score. Failures become incidents. Headline demo: a small sklearn model degrades on corrupted data without the gate, and the gate blocks the corrupted data.

This is a learning + portfolio project. The owner wants to **understand every important piece**, not just receive working code.

## Source-of-truth files

- `AGENTS.md`: rules and settled decisions (this file)
- `docs/ROADMAP.md`: slices and tasks with acceptance criteria
- `docs/STATE.md`: current status; **you update it at the end of every task**
- `docs/adr/`: one short ADR per significant decision
- `docs/LEARNING_LOG.md`: short explanations for the owner (see "Learning mode")
- `docs/DEMO.md`: target demo scenario.

If these files conflict with a chat instruction, follow the chat instruction, then flag the conflict and update the docs.

## Working agreement

1. **One task at a time**, taken from `docs/ROADMAP.md` (the owner will name it). Do not start the next task or slice on your own.
2. **Plan first for non-trivial tasks.** Post a short plan (files to touch, approach, tests) before editing. Proceed unless the plan needs an architecture change or a new dependency. In that case, stop and ask.
3. **Stay in scope.** No drive-by refactors, renames, or reformatting of unrelated code.
4. **Tests ship with code.** A task is not done without passing tests.
5. **Smallest fix when debugging.** Find the root cause, explain it in 2-3 lines, fix the smallest thing, re-run tests. Do not rewrite a component to dodge an error.
6. **Never** run `terraform apply`, AWS CLI mutations, `git push`, force-push, or anything that spends money or touches remote systems. Prepare the commands and let the owner run them. Never commit secrets; use `.env.example`.
7. **Small commits.** One logical change per commit, imperative message (`add null check`, `add PSI with tests`). Do not squash or rewrite history.
8. **Dependencies:** add only with a stated reason in `docs/STATE.md`. Do not add Great Expectations, Evidently, or Pandera as runtime dependencies. They may be used as **dev-only** cross-checks in tests.
## Python environment

- The owner creates and activates the virtual environment (`.venv/`, Python 3.12). Do not create or recreate it. Assume it is active.
- `pyproject.toml` is the source of truth for dependencies, with optional groups: runtime (default) and `dev` (pytest, httpx, ruff, etc.). Do not hand-edit installed packages.
- Do not create or recreate the virtual environment, and do not run `pip install` yourself. When a task adds a dependency, declare it in `pyproject.toml`, list it with the reason in `docs/STATE.md`, and tell the owner to run `pip install -e ".[dev]"` and regenerate `requirements.txt` from `pyproject.toml`.
- `.venv/` and `__pycache__/` stay in `.gitignore`.
- Never treat `requirements.txt` as the source of truth; regenerate it from `pyproject.toml` whenever a task adds a dependency.



## Settled architecture decisions

Do not change these without asking. Record changes as ADRs.

| ADR | Decision |
|-----|----------|
| 001 | Modular monolith: one FastAPI app + one worker process. No microservices. |
| 002 | `quality/` and `drift/` are **pure libraries**: no FastAPI, SQLAlchemy, boto3, or direct filesystem access. API, CLI, and worker are thin wrappers. |
| 003 | Data contracts are **YAML files in git** (`contracts/`), loaded and stored with a content hash and version. |
| 004 | Events use a **Postgres outbox + `FOR UPDATE SKIP LOCKED`** queue behind a `MessageQueue` interface. Retry with backoff, dead-letter table, idempotency keys. SQS adapter later. No Redis/Kafka unless a measurement justifies it. |
| 005 | Infra behind interfaces: `ObjectStorage` (Local, S3), `MessageQueue` (Postgres, SQS), `Notifier` (Log, Slack, SNS). |
| 006 | Scoring is a transparent weighted formula with per-check sub-scores and an explanation string. No opaque scores. |
| 007 | Severity thresholds and score weights live in config, not hardcoded. |
| 008 | Drift decisions combine statistical significance **and** effect size (KS statistic, PSI), because p-values alone over-trigger on large samples. |

## Stack

Python 3.12, FastAPI, Uvicorn, Pydantic, SQLAlchemy, Alembic, PostgreSQL, pandas, numpy, pyarrow, scipy, scikit-learn, pytest, httpx, ruff, Docker, Docker Compose, GitHub Actions. Frontend later: React, TypeScript, Vite, Tailwind, Recharts.

Later, only at the slice that needs them: Prometheus, Grafana, Terraform, AWS (S3, RDS, ECS/Fargate, ECR, SQS, SNS, Secrets Manager, IAM).

**Not building:** Kafka, Spark, Kubernetes, model registry, feature store, multi-tenancy.

## Hardware constraint

The owner's machine has 8 GB RAM. Keep the local Docker stack small (Postgres + API + worker; add others only when their slice requires). Do not default to heavy services.

## Repo layout (target)

```
backend/app/{api,core,models,schemas,repositories,services,quality,drift,incidents,events,workers,adapters}/
backend/app/{cli.py,main.py}
backend/tests/{unit,integration,e2e}/
frontend/        contracts/        datasets/        examples/ml_pipeline/
infrastructure/terraform/        docs/{adr}/        docker/        .github/workflows/
```

## Core interfaces (keep stable)

Each check implements one interface and returns a structured result:

```
CheckResult: check_name, status (PASS|WARN|FAIL), severity, expected, observed,
             affected_columns, message
GateResult:  decision (PASS|WARN|BLOCK), score, reasons[], run_id
```

CLI contract: `dq check --data <file> --contract <yaml>` prints a report; exit code `0` for PASS/WARN and non-zero for BLOCK.

## Commands

Update this section as tooling is created.

```
pytest -q                     # all tests
pytest backend/tests/unit -q  # fast tests
ruff check . && ruff format --check .
python datasets/generate.py
dq check --data datasets/fixtures/normal.csv --contract contracts/customer_data.yaml
python examples/ml_pipeline/run_demo.py
python examples/drift_detection/run_demo.py
python -m app.workers.worker
python examples/incidents/run_demo.py
python -m alembic upgrade head
uvicorn app.main:app --app-dir backend --reload --env-file .env
```

## Database

- PostgreSQL runs natively on the owner's machine at localhost:5432. Do not start Docker for the database.
- Read `DATABASE_URL` and `TEST_DATABASE_URL` from `.env`. Integration tests use only the `datagate_test` database and may create and drop tables there. Never run tests against `datagate`.
- The Compose `db` service is optional and not used for development until the full-stack Compose task (6.1).


## Definition of done (every task)

- Acceptance criteria in `docs/ROADMAP.md` met
- New/changed behavior covered by tests; `pytest` and `ruff` pass
- `docs/STATE.md` updated (completed, next 3 tasks, bugs, new dependencies)
- `docs/LEARNING_LOG.md` entry added
- ADR added if a significant decision was made
- Final message to the owner: what changed, how to run/verify it, anything uncertain (short, no filler)
