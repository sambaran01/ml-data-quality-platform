# Learning log

## 5.1 Frontend foundation
- **What it does:** Creates a React + TypeScript application shell and typed HTTP client for the platform's persisted API resources.
- **Why this design:** The UI consumes explicit request/response types and keeps transport error handling in one place; a generated OpenAPI client was deferred to avoid introducing a code-generation step.
- **Key idea:** API payload types mirror the backend's snake_case JSON contract; `request<T>` centralizes base URL, status checks, and JSON parsing.
- **Verify it yourself:** `cd frontend; npm run typecheck && npm run build`.

## 5.2 Overview and dashboard reads
- **What it does:** Shows platform counts, recent persisted gate runs, and a chronological score trend; the backend exposes read-only summary and trend endpoints.
- **Why this design:** Aggregates are computed from the same persisted tables as run/incident APIs, so the overview needs no cache or duplicated state.
- **Key idea:** The trend joins `quality_runs -> dataset_versions -> datasets` and reverses the newest-first limited query for chronological charting.
- **Verify it yourself:** `GET /dashboard/summary` and `GET /dashboard/score-trend`, or open the frontend Overview.

## 5.3 Dataset inventory and detail
- **What it does:** Lists registered datasets and shows their immutable versions, gate scores/checks, and persisted drift evidence.
- **Why this design:** Detail reads are dataset-scoped over persisted API records, so the browser remains a presentation layer rather than a second evaluator.
- **Key idea:** A score belongs to a dataset version; drift evidence links its current version to a selected reference version.
- **Verify it yourself:** Open `/datasets`, select a dataset, and compare the version IDs in the drift section with `GET /datasets/{id}/drift-runs`.

## 5.4 Incident workflow
- **What it does:** Filters incidents by lifecycle state, displays failure evidence and the audit timeline, and submits acknowledge/resolve transitions.
- **Why this design:** The dashboard calls the same transition endpoint as other clients; the server remains authoritative about valid status changes.
- **Key idea:** An incident is actionable while OPEN or ACKNOWLEDGED; RESOLVED and IGNORED are terminal states with a retained transition history.
- **Verify it yourself:** Open an incident, acknowledge it, then resolve it and inspect the appended activity events.

## 5.5 Contract view and seeded demo
- **What it does:** Lists immutable contract versions, displays parsed column rules and source YAML, and seeds healthy/corrupted/fixed customer data through public APIs.
- **Why this design:** The seeder behaves like a real pipeline client; it does not write directly to database tables or bypass the outbox worker.
- **Key idea:** v1 establishes a healthy reference; v2 is compared with that baseline and blocks; v3 returns to the healthy distribution, then resolves the incident with an audited transition.
- **Verify it yourself:** Start API and worker, run `python examples/dashboard/seed_demo.py`, then inspect `/datasets`, `/incidents`, and `/contracts` in the UI.

## 6.1 Lightweight Compose stack
- **What it does:** Builds a slim Python API/worker image and a Node-built static frontend, then starts them with an isolated Postgres and one-shot migration job.
- **Why this design:** Compose service URLs use the internal `db` network and the database publishes no host port, preserving the owner's native PostgreSQL service.
- **Key idea:** `depends_on` health/completion conditions form the startup chain: healthy DB → successful migration → healthy API → frontend.
- **Verify it yourself:** `docker compose up --build`, then check `http://localhost:8000/health` and `http://localhost:5173`.

## 6.2 Prometheus and Grafana observability
- **What it does:** Exposes API, quality-gate, and worker metrics; Prometheus scrapes them and Grafana provisions an operations dashboard.
- **Why this design:** Counters and histograms are process-local, while queue depth and active incidents are queried from PostgreSQL on scrape so multiple processes do not invent divergent gauge state.
- **Key idea:** Histogram buckets support quantiles (such as p95 latency); counters are queried as rates, and persisted gauges report the current count of PENDING/PROCESSING events and OPEN/ACKNOWLEDGED incidents.
- **Verify it yourself:** Start the monitoring profile, run the demo seeder, then inspect `http://localhost:3000/d/datagate-ops/datagate-operations`.

## 6.3 Structured logs and correlation IDs
- **What it does:** Writes one JSON object per log event and carries request IDs through HTTP handling and run IDs through gate/worker events.
- **Why this design:** Context variables keep identifiers scoped to concurrent requests without threading them through every function signature; hosts can still install their own logging handlers.
- **Key idea:** A correlation ID joins records across a request or event path; request IDs are validated UUIDs, while run IDs come from persisted gate results or the outbox payload.
- **Verify it yourself:** Call `/health` with `X-Request-ID`, inspect the echoed response header, and parse the JSON request log for that identifier.

## 6.4 JWT authentication and roles
- **What it does:** Stores salted scrypt password hashes, issues 30-minute JWTs at login, and gates write routes by Admin, Engineer, or Viewer role.
- **Why this design:** Short-lived signed claims avoid opening a second database transaction during authorization; a database-backed token denylist was deferred as unnecessary for this local single-user demo.
- **Key idea:** The server verifies HS256 signature, expiry, subject UUID, and role before matching the role against the route policy; password checks use constant-time digest comparison.
- **Verify it yourself:** Create an Admin with `python scripts/create_admin.py admin`, sign in through `/auth/login`, then try a dataset write as Viewer and Engineer.

## 6.5 Quality-engine benchmarks
- **What it does:** Runs the configured in-memory pandas checks and scoring on deterministic 10K, 100K, and 1M row frames in isolated subprocesses.
- **Why this design:** Fresh processes make RSS comparable between sizes, and generating the frame before timing keeps storage and API costs out of the engine measurement.
- **Key idea:** Throughput is `rows / elapsed_seconds`; peak RSS includes the resident input frame, and a separate diagnostic pass identifies the slowest individual check.
- **Verify it yourself:** Run `python scripts/benchmark_quality.py`; the script prints the current machine's results as a Markdown table.

## 6.6 Dataframe-engine decision
- **What it does:** Records why the current implementation stays on pandas rather than adding Polars or DuckDB.
- **Why this design:** The existing engine clears the measured one-million-row workload in 0.609 seconds and 193.6 MiB RSS, so another execution path has no demonstrated need yet.
- **Key idea:** A baseline for one engine can establish whether current capacity is sufficient, but cannot prove how an unmeasured alternative compares.
- **Verify it yourself:** Rerun `python scripts/benchmark_quality.py` on the target machine and compare its latency/RSS with ADR-009's baseline.

## 7.1 Terraform cloud foundation
- **What it does:** Describes a small AWS environment with a public ALB, private app/database subnets, managed PostgreSQL, object storage, and two ECS tasks.
- **Why this design:** Reusable modules keep network, persistence, and compute boundaries legible; an initial zero task count lets infrastructure and ECR exist before the first app image is published.
- **Key idea:** Security groups express the intended traffic path: internet to ALB, ALB to API, and API/worker to PostgreSQL; task IAM only grants object access and secret reads.
- **Verify it yourself:** From `infrastructure/terraform/environments/dev`, run `terraform init -backend=false`, `terraform fmt -check -recursive ../../..`, and `terraform validate` after installing Terraform locally.

## 7.2 S3 object storage adapter
- **What it does:** Stores and retrieves dataset bytes from S3 through the existing `ObjectStorage` contract, while local development keeps using the filesystem adapter.
- **Why this design:** The AWS client is constructed only when the S3 backend is selected, and it uses the standard AWS credential chain rather than passing credentials through application code.
- **Key idea:** Both adapters enforce identical logical key rules and treat reads/deletes of absent keys consistently (`FileNotFoundError` and `False`).
- **Verify it yourself:** Run `.venv/Scripts/python.exe -m pytest -q --basetemp=.pytest-tmp backend/tests/unit/test_storage_adapters.py backend/tests/unit/test_local_storage.py`.

## 7.3 Manual OIDC release
- **What it does:** Publishes a commit-tagged backend image only when manually dispatched, then pauses for environment approval before applying the ECS image update.
- **Why this design:** GitHub OIDC gives short-lived AWS role credentials, while separate roles and an environment reviewer gate separate publishing from deployment authority.
- **Key idea:** OIDC trust is constrained by the JWT `sub` claim (repository/ref for ECR publishing, repository/environment for deployment); no static AWS key is stored in GitHub.
- **Verify it yourself:** Inspect the workflow trigger, repository variables, role trust policy conditions, and `dev` environment reviewer setting before dispatching it.

## 7.4 Cloud teardown and cost
- **What it does:** Provides a guarded PowerShell teardown path and a resource-level estimate for running the dev stack continuously.
- **Why this design:** The S3 data bucket requires an explicit destructive flag at teardown, while the remote state bucket stays outside the stack so Terraform can record that destruction.
- **Key idea:** Hourly fixed costs dominate tiny dev stacks: NAT is `$0.045 x 730 = $32.85` before its public IPv4 address and per-GB processing, and the ALB also bills while idle.
- **Verify it yourself:** Review the estimate and AWS Pricing Calculator, then use `scripts/terraform_destroy.ps1` only after confirming the selected AWS profile and typing `datagate-dev`.

## Measured performance and README
- **What it does:** Records repeated quality, loading, drift, API, and worker measurements beside the project guide.
- **Why this design:** Raw samples and one command make the reported medians checkable on another machine; cloud costs and unavailable coverage remain explicitly unmeasured.
- **Key idea:** Throughput is `rows / elapsed time`; PSI is `Σ (current share − reference share) ln(current share / reference share)`.
- **Verify it yourself:** Run `python benchmarks/run_all.py`, then `python scripts/check_readme.py`.

## README system architecture diagram
- **What it does:** Shows how the dashboard and pipeline use the API, how quality runs reach the database and storage, and how blocked runs become notifications.
- **Why this design:** It makes the modular monolith and the separate worker responsibilities visible without suggesting the pure libraries depend on infrastructure.
- **Key idea:** A blocked run and its outbox event commit together, then a worker processes the durable event.
- **Verify it yourself:** Run `python scripts/check_readme.py` and inspect the Architecture section.

## Kinetic Orange frontend foundation
- **What it does:** Centralizes the strict three-color palette, responsive type and spacing scale, local font faces, and shared query client.
- **Why this design:** CSS variables keep the palette auditable, while Latin font subsets keep bundled fonts smaller and available offline.
- **Key idea:** Interface colors and type choices resolve from tokens, so components do not introduce extra colors or remote font requests.
- **Verify it yourself:** Run `npm run build` from `frontend/` and inspect emitted font assets.

## Frontend shell and navigation
- **What it does:** Routes signed in users to lazy loaded workspace pages and shows the role and API health in a responsive shell.
- **Why this design:** A shared shell keeps route behavior consistent while error boundaries isolate a broken page from the rest of the workspace.
- **Key idea:** The signed token contains the subject and role; a 401 clears it and redirects through the same login path.
- **Verify it yourself:** Start the frontend and backend, sign in, then refresh a nested route.

## Kinetic Orange workspace
- **What it does:** Gives each quality workflow a shared visual system and renders run evidence, drift, distributions, and incident history.
- **Why this design:** D3 SVG keeps charts light and lets each mark expose keyboard focus, labels, and an accessible data table.
- **Key idea:** The selected run and column live in the URL, while Query caches API state and restores cached incident state if a transition fails.
- **Verify it yourself:** Run `npm test` in `frontend/`, then `npm run build` and `node scripts/capture-screenshots.mjs` with the Compose demo running.
