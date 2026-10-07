# STATE

Updated by the agent at the end of every task. Keep it short and current.

- **Current slice / task:** Slice 7.4 complete
- **Last updated:** 2026-10-07

## Owner context
- Experience: `3rd yr CSE STUDENT comfortable with python , aws , devops tools , ml algos , ml-lifecycle `
- Hours per week: `5hr/week`
- AWS budget: `50$`

## Completed
- 0.1-0.4 Foundation implementation
- 1.1 Seeded data fixture generator for all seven scenarios
- 1.2 Structured numeric, categorical, and dataset profiles
- 1.3 YAML contract validation and source hash
- 1.4-1.6 Schema, type, null, range, categorical, duplicate, uniqueness, and row-count checks
- 1.7 Configured weighted scoring with per-check explanations
- 1.8 `dq check` CLI and gate exit codes
- 1.9 Healthy-versus-corrupted sklearn demo
- 2.1 SQLAlchemy persistence models and reversible Alembic schema migration
- 2.2 Transaction-neutral repositories with PostgreSQL integration tests
- 2.3 ObjectStorage protocol and path-safe LocalStorage adapter
- 2.4 Dataset registration, listing, lookup, deletion, and CSV version upload API
- 2.5 YAML contract creation and versioned read endpoints
- 2.6 Stored-data quality gate, persisted check evidence, and quality-run query endpoints
- 3.1 Hand-implemented numeric Population Stability Index
- 3.2 SciPy KS test gated by both p-value and configured effect size
- 3.3 Categorical Jensen-Shannon divergence with missing/unseen category handling
- 3.4 Pinned/previous-healthy reference selection and persisted drift runs
- 3.5 Drift checks integrated into gate scoring and documented
- 3.6 Evidently development cross-check and stable-versus-shifted drift demo
- 4.1 Incident model and repeated-failure deduplication engine
- 4.2 Incident list/detail API, audited lifecycle events, and transition validation
- 4.3 Transactional PostgreSQL outbox and `MessageQueue` interface
- 4.4 Worker leasing, exponential retries, and dead-letter persistence
- 4.5 Durable idempotency receipts prevent replayed effects
- 4.6 Log notifications and optional Slack incoming webhook adapter
- 4.7 Crash recovery and end-to-end incident resilience tests

- Slice 6.1 Slim multi-stage containers and isolated default Compose stack
- Slice 6.2 Prometheus instrumentation and provisioned Grafana operations dashboard
- Slice 6.3 Structured JSON logs with request and run correlation IDs
- Slice 6.4 JWT login, role-protected mutations, admin/role bootstrap script, and user migration
- Slice 6.5 Reproducible 10K/100K/1M quality-engine benchmark with throughput, latency, RSS, and bottleneck results
- Slice 6.6 ADR-009 defers Polars and DuckDB based only on measured 6.5 results

## In progress
- Slice 7 cloud foundation

## Next 3 tasks
1. Owner review of AWS role policies before first deploy
2. Install Terraform locally and validate/plan with non-mutating checks
3. Cloud deployment walkthrough after owner review

## Decisions
- ADR-001 to ADR-008 accepted (see AGENTS.md)
- Pending approval: (none)

## Dependencies added (with reason)
- FastAPI and Uvicorn: API foundation and local serving
- pytest and HTTPX: endpoint tests without a running server
- Ruff: linting and formatting checks in local work and CI
- NumPy and pandas: deterministic fixtures, CSV handling, and dataset profiling
- Pydantic: validated structured profile, contract, check, and gate results
- PyYAML: safe YAML contract and scoring configuration parsing
- scikit-learn: reproducible model degradation demo
- SQLAlchemy: persistence models and repositories for Slice 2
- Alembic: versioned schema migrations
- psycopg[binary]: PostgreSQL 18 connectivity without a system driver install
- python-dotenv: load local DATABASE_URL configuration for the API and migrations
- SciPy: two-sample Kolmogorov-Smirnov testing for numeric drift
- prometheus-client: API and worker metrics exposition, histograms, counters, and persisted-state gauges
- PyJWT: short-lived signed bearer tokens for Admin, Engineer, and Viewer route authorization
- psutil (dev only): cross-platform process RSS sampling in the runnable quality-engine benchmark
- Evidently (dev only): independent data-drift cross-check in tests
- React, React DOM, React Router, TypeScript, Vite, Tailwind CSS, and Recharts: typed dashboard, navigation, and quality/drift visualizations
- Lucide React: consistent accessible interface icons
- boto3: AWS SDK used by the S3-backed ObjectStorage adapter (added in task 7.1)

## Known bugs / TODOs
- `requirements.txt` is a pip-freeze snapshot; `pyproject.toml` remains the dependency source of truth.
- FastAPI's Starlette TestClient emits an upstream httpx deprecation warning; tests still pass.
- Slice 6.1 Compose smoke test and Slice 6.2 monitoring-profile scrape/dashboard checks passed. Docker volumes remain for subsequent local use; all containers were stopped with `docker compose --profile monitoring down`.
- JWT roles are carried in 30-minute signed tokens; a role or active-state change takes effect for new logins, while existing tokens expire within 30 minutes.
- The pandas quality engine processed the 1M-row benchmark in 0.609 seconds at 193.6 MiB peak RSS; duplicate-row detection was the slowest check at 1M.
- ADR-009 defers Polars/DuckDB: pandas completed the 1M-row benchmark in 0.609 seconds at 193.6 MiB peak RSS; candidate engines were not separately benchmarked.
- Terraform CLI is not installed in this environment, so `terraform fmt` and `terraform init -backend=false && terraform validate` could not be run for task 7.1.
- Pytest needs `--basetemp=.pytest-tmp` because the default Windows temp path is outside the writable workspace. Targeted storage tests pass (15); full `pytest -q` stalls without output for more than 60 seconds in this execution environment and was interrupted.
- Slice 7.3 uses OIDC with separate ECR-push and protected-environment deploy roles; required GitHub variables and trust claims are documented in `docs/cloud-deploy.md`.
- Slice 7.4 adds an explicit confirmation teardown script and us-east-1 monthly estimate (~$95-$110); this exceeds the recorded $50 monthly budget, so this architecture is for brief demos only.

## Open questions
(none)
