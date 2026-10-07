# STATE

Updated by the agent at the end of every task. Keep it short and current.

- **Current slice / task:** Kinetic Orange frontend redesign complete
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
- README performance suite records five measured runs after one discarded warmup for sections A through F, plus fixture, drift, model, and test collection results
- README rewritten with the measured summary, reproducible commands, project guide, limitations, and a passing prose rules checker
- README system architecture diagram expanded to show API boundaries, evaluation libraries, storage adapters, outbox, worker, notifiers, and monitoring
- Frontend Kinetic Orange token system, self-hosted Latin font subsets, React Query provider, and Vitest scripts established
- Frontend shell now has centered pill navigation, responsive menu, JWT role display, API health footer, route boundaries, loading fallback, and login view
- Frontend shell uses React Router route splitting, React Query context, role-aware auth utilities, retry boundaries, and status/permission tests
- Frontend Overview, Datasets, dataset detail, Incidents, incident detail, Contracts, and Login redesigned around the Kinetic Orange system
- Dataset detail adds a capped 10,000-row distribution endpoint, accessible SVG trend/distribution charts, evidence matrix, drift effect size, and URL-selected run/column state
- Frontend incident transitions use optimistic TanStack Query updates with rollback, and server state polls only while the tab is visible
- Compose frontend serves deep links through nginx history fallback, caches fingerprinted assets, and bundles the three approved font families
- Playwright screenshots captured at 1440px and 390px for Overview, dataset detail, Incidents, incident detail, Contracts, and Login; screenshot runner asserts no horizontal overflow

## In progress
- None

## Next 3 tasks
1. Install the declared `pytest-cov` development dependency and record coverage on the same test suite
2. Capture Grafana screenshots when the monitoring profile is running
3. Owner review of AWS role policies before any deployment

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
- pytest-cov (dev only): coverage reporting for the README quality report; declared but not installed in this environment
- React, React DOM, React Router, TypeScript, Vite, and Tailwind CSS: typed dashboard, deep links, and styling tokens
- Lucide React: consistent accessible interface icons
- boto3: AWS SDK used by the S3-backed ObjectStorage adapter (added in task 7.1)
- TanStack Query: cache and coordinate frontend API server state
- D3 array, scale, and shape: render compact, accessible SVG data visualizations without the larger chart library
- Fontsource Archivo Black, Space Mono, and Inter: bundle display, metadata, and body fonts for offline Docker builds
- Vitest and Testing Library with jsdom (dev only): cover status encoding, permissions, URL filters, and mutation rollback
- Playwright (dev only): capture repeatable desktop and mobile screenshots against seeded API data
- @types/d3-array, @types/d3-scale, and @types/d3-shape (dev only): type declarations for D3 visualization modules

## Known bugs / TODOs
- `requirements.txt` is a pip-freeze snapshot; `pyproject.toml` remains the dependency source of truth.
- FastAPI's Starlette TestClient emits an upstream httpx deprecation warning; tests still pass.
- Slice 6.1 Compose smoke test and Slice 6.2 monitoring-profile scrape/dashboard checks passed. Docker volumes remain for subsequent local use; all containers were stopped with `docker compose --profile monitoring down`.
- JWT roles are carried in 30-minute signed tokens; a role or active-state change takes effect for new logins, while existing tokens expire within 30 minutes.
- The latest pandas quality run processed 1M rows in a median 1.1456 seconds at 195.7 MiB peak RSS; duplicate detection was the slowest check at 100K and 1M.
- ADR-009 defers Polars and DuckDB. Candidate engines were not separately benchmarked.
- Full pytest passes with `--basetemp=.pytest-tmp`; coverage remains unmeasured until pytest-cov is installed.
- The current environment cannot access the Docker Desktop pipe, so Docker measurements and screenshots were not captured.
- Terraform validation was completed in the preceding infrastructure task; no Terraform apply has been run.
- Slice 7.3 uses OIDC with separate ECR-push and protected-environment deploy roles; required GitHub variables and trust claims are documented in `docs/cloud-deploy.md`.
- Slice 7.4 adds an explicit confirmation teardown script and us-east-1 monthly estimate (~$95-$110); this exceeds the recorded $50 monthly budget, so this architecture is for brief demos only.

## Open questions
(none)
