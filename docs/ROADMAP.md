# ROADMAP

Tasks are sized for 1-3 hours. Work in order. Do not begin a slice until the previous one is confirmed done by the owner. Task IDs are used in prompts (for example "do task 1.4").

## Slice 0: Foundation (about 2 days)

| ID | Task | Acceptance criteria |
|----|------|--------------------|
| 0.1 | Repo skeleton, `.gitignore`, `pyproject.toml`,`.venv/` in .gitignore and the dev dependency group. (Python 3.12), ruff config, README stub | Layout from AGENTS.md exists; `ruff check .` passes |
| 0.2 | FastAPI app with `GET /health` + test (httpx) | `/health` returns `{"status":"healthy"}`; test passes |
| 0.3 | `docker-compose.yml` with Postgres; `.env.example` | `docker compose up -d db` works; no secrets committed |
| 0.4 | GitHub Actions: ruff + pytest on push | Workflow file present; passes locally via `act` or on first push |

**Slice done when:** fresh clone + documented commands gives a working `/health`, passing tests, and green CI.

## Slice 1: Core engine + CLI gate (weeks 1-3)

| ID | Task | Acceptance criteria |
|----|------|--------------------|
| 1.1 | Fixture generator `datasets/generate.py` (fixed seed) producing `normal`, `missing_values`, `schema_changed`, `invalid_ranges`, `duplicates`, `distribution_shift`, `corrupted` CSVs | Deterministic output; each file has the documented defect; test asserts the defects |
| 1.2 | Profiling: numeric, categorical, dataset-level | Structured profile (Pydantic); unit tests with hand-computed values |
| 1.3 | YAML contract schema + loader (required cols, type, nullable, min/max, allowed values, regex, unique, max missing %) | Invalid contracts rejected with clear errors; contract hash computed; example in `contracts/customer_data.yaml` |
| 1.4 | `QualityCheck` interface + `CheckResult`; SchemaCheck, TypeCheck | Unit tests including `schema_changed.csv` |
| 1.5 | NullCheck, RangeCheck | Detects `missing_values.csv` and `invalid_ranges.csv`; thresholds from config |
| 1.6 | CategoricalCheck, DuplicateCheck, UniquenessCheck, RowCountCheck | One test per check using fixtures |
| 1.7 | Scoring engine (weights, thresholds, PASS/WARN/CRITICAL, explanation text) | Same inputs give same score; explanation lists each sub-score; weights from config |
| 1.8 | CLI `dq check` (exit codes as in AGENTS.md) | Passes `normal.csv`; non-zero on `invalid_ranges.csv`, `missing_values.csv`, `corrupted.csv` (clear error, not stack trace) |
| 1.9 | `examples/ml_pipeline/`: train sklearn model on healthy data; evaluate on bad data; run gate before training | Script prints metric on healthy vs corrupted data and shows the gate blocking; reproducible |

**Slice done when:** CLI gate works on all fixtures, every check is unit-tested, and the model-degradation demo runs end to end.

## Slice 2: Persistence + API (weeks 4-5)

| ID | Task | Acceptance criteria |
|----|------|--------------------|
| 2.1 | SQLAlchemy models + Alembic migration: datasets, dataset_versions, contracts, quality_runs, check_results | Migration applies cleanly on empty DB and downgrades |
| 2.2 | Repository layer | Integration tests against real Postgres |
| 2.3 | `ObjectStorage` interface + `LocalStorage` | Engine reads data through the interface, not file paths |
| 2.4 | Dataset + version endpoints (register, list, get, delete, upload CSV) | Version stored with hash, row count |
| 2.5 | Contract endpoints (create/get; load from YAML) | Versioned; hash stored |
| 2.6 | Quality-run endpoints + `POST /pipeline/quality-gate` | Gate returns `GateResult`; run and results persisted and queryable |

## Slice 3: Drift detection (weeks 6-7)

| ID | Task | Acceptance criteria |
|----|------|--------------------|
| 3.1 | PSI (numeric) implemented by hand | Matches reference implementation in tests; edge cases (empty bins, constant column) handled |
| 3.2 | KS (numeric) via scipy with effect-size handling (ADR-008) | Tests on known distributions |
| 3.3 | Categorical comparison + Jensen-Shannon | Unseen/missing categories handled |
| 3.4 | Reference selection (previous healthy version or pinned baseline) + drift persistence | `distribution_shift.csv` flagged; normal vs itself not flagged |
| 3.5 | Drift integrated into scoring; docs on when to use each method | Score and explanation include drift; short doc `docs/drift.md` |
| 3.6 | Dev-only cross-check against Evidently/scipy | Tolerance-based test passes |

## Slice 4: Incidents + events (weeks 8-10)

| ID | Task | Acceptance criteria |
|----|------|--------------------|
| 4.1 | Incident model + engine (creation rules, severity, dedup of repeats) | Repeated failing runs do not spawn duplicate incidents |
| 4.2 | Incident API + lifecycle (OPEN, ACKNOWLEDGED, RESOLVED, IGNORED) with incident events | Invalid transitions rejected |
| 4.3 | Outbox table + `MessageQueue` interface + Postgres implementation | Enqueue is atomic with the quality run commit |
| 4.4 | Worker process: consume, retry with backoff, dead-letter | Failing handler is retried N times, then dead-lettered |
| 4.5 | Idempotency keys | Same event delivered twice produces one incident |
| 4.6 | `Notifier` interface: Log, then Slack webhook | Notification failures retried, never crash the worker |
| 4.7 | Resilience tests | Worker killed mid-event: no loss, no duplicates |

## Slice 5: Dashboard (weeks 11-12)

| ID | Task | Acceptance criteria |
|----|------|--------------------|
| 5.1 | Vite + React + TS + Tailwind scaffold; API client with types | Builds; talks to API |
| 5.2 | Overview page (counts, recent runs, score trend) | Real data from API |
| 5.3 | Datasets list + dataset detail (score, checks, drift charts) | Recharts used for trends |
| 5.4 | Incidents list/detail with acknowledge/resolve | State changes persist |
| 5.5 | Contract view; full demo scenario clickable end to end | Screenshots/GIF captured for README |

## Slice 6: Ops hardening (weeks 13-14)

| ID | Task | Acceptance criteria |
|----|------|--------------------|
| 6.1 | Full Docker Compose (api, worker, db, frontend) | One command starts everything on 8 GB |
| 6.2 | Prometheus metrics + one Grafana dashboard | Latency, runs, failures, queue depth visible |
| 6.3 | Structured JSON logs with request/run IDs | Logs parseable |
| 6.4 | Minimal JWT auth with roles (Admin, Engineer, Viewer) | Endpoints protected; role tests |
| 6.5 | Benchmarks at 10K / 100K / 1M rows | Table in README: rows/sec, latency, peak memory; bottleneck noted |
| 6.6 | Decide on Polars/DuckDB based on 6.5 only | Written decision (ADR) with numbers |

## Slice 7: Cloud (weeks 15-16)

| ID | Task | Acceptance criteria |
|----|------|--------------------|
| 7.1 | Terraform: VPC, S3, RDS, ECR, ECS/Fargate + ALB, IAM, Secrets Manager | `terraform validate` and `plan` clean (owner runs apply) |
| 7.2 | `S3Storage` adapter | Tested against mock/localstack-style test, same interface tests as LocalStorage |
| 7.3 | CI builds and pushes image (manual-approval deploy) | Workflow documented |
| 7.4 | Teardown script + cost notes | `terraform destroy` path documented |

## Stretch (only after Slice 7)

SDK/Airflow or Prefect task example, GitHub Action wrapper for the gate, Parquet/Polars path, SQS adapter, Kafka design doc.
