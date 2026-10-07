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

## Slice 1.1: Deterministic fixtures
- **What it does:** Generates seven customer CSVs with one seeded random generator.
- **Why this design:** Building each defect from the same healthy sample keeps comparisons understandable.
- **Key idea:** A fixed seed makes pseudo-random samples repeatable; missing rate is null count divided by row count.
- **Verify:** Run `python datasets/generate.py` twice and compare the output files.

## Slice 1.2: Dataset profiles
- **What it does:** Summarizes numeric, categorical, and dataset-level properties in validated models.
- **Why this design:** Hand-computed summary statistics stay explainable; an opaque profiler library was unnecessary.
- **Key idea:** Missing percent is `missing_count / row_count * 100`; standard deviation uses the sample denominator `n - 1`.
- **Verify:** Run `pytest backend/tests/unit/test_profiles.py -q`.

## Slice 1.3: YAML contracts
- **What it does:** Validates contract fields and returns a SHA-256 for the exact YAML source.
- **Why this design:** Safe YAML parsing plus strict Pydantic models reject unsupported or malformed rules clearly.
- **Key idea:** SHA-256 identifies the precise contract text, including formatting, for version traceability.
- **Verify:** Run `pytest backend/tests/unit/test_contracts.py -q`.

## Slice 1.4: Schema and type checks
- **What it does:** Compares dataframe columns and observed value types with contract rules.
- **Why this design:** A small protocol lets checks be tested independently and composed by the engine.
- **Key idea:** Integer columns allow nulls but require every present numeric value to have zero fractional part.
- **Verify:** Run `pytest backend/tests/unit/test_schema_checks.py -q`.

## Slice 1.5: Missing and range checks
- **What it does:** Measures missing rates and counts values outside declared bounds.
- **Why this design:** Contract limits describe what is acceptable; config sets when a failure becomes critical.
- **Key idea:** Missing percentage is `100 * null_count / rows`; range checks count values below min and above max.
- **Verify:** Run `pytest backend/tests/unit/test_numeric_checks.py -q`.

## Slice 1.6: Categorical and dataset checks
- **What it does:** Checks allowed values, regex rules, whole-row duplicates, declared uniqueness, and row count.
- **Why this design:** Each check reports the affected columns and evidence instead of collapsing failures to a boolean.
- **Key idea:** Duplicate-row counts and per-column uniqueness answer different questions; rows with missing fields are excluded from exact-duplicate evidence.
- **Verify:** Run `pytest backend/tests/unit/test_dataset_checks.py -q`.

## Slice 1.7: Weighted scoring
- **What it does:** Converts check outcomes to a score and PASS/WARN/BLOCK with a reason per check.
- **Why this design:** Configured weights make the score auditable and tunable without editing statistical code.
- **Key idea:** Score is `sum(weight * credit)`, where PASS earns 1, WARN earns configured credit, and FAIL earns 0.
- **Verify:** Run `pytest backend/tests/unit/test_scoring.py -q`.

## Slice 1.8: CLI gate
- **What it does:** Loads CSV and YAML inputs, runs checks, and prints the gate report.
- **Why this design:** File access and presentation stay in the CLI wrapper; the quality engine remains in-memory and pure.
- **Key idea:** Exit code 2 marks BLOCK, while PASS and WARN return 0 for pipeline integration.
- **Verify:** Run `dq check --data datasets/fixtures/corrupted.csv --contract contracts/customer_data.yaml`.

## Slice 1.9: Model demo
- **What it does:** Compares healthy and corrupted training on a clean holdout, then gates corrupted input.
- **Why this design:** A fixed train/test split and seed make the degradation example repeatable.
- **Key idea:** The protected training path fits only after the gate decision and stops on BLOCK.
- **Verify:** Run `python examples/ml_pipeline/run_demo.py`.

## Slice 2.1: Persistence schema
- **What it does:** Stores dataset identities and versions, contracts, quality runs, and per-check results in PostgreSQL.
- **Why this design:** UUID keys and foreign keys preserve relationships; Alembic records schema changes while SQLAlchemy models remain the application mapping.
- **Key idea:** A dataset is stable identity, while each immutable dataset version carries its content hash and row count.
- **Verify:** Run `alembic upgrade head` and `alembic downgrade base` with `DATABASE_URL` set to `datagate_test`.

## Slice 2.2: Repositories
- **What it does:** Centralizes database reads and writes for datasets, immutable versions, contracts, and quality runs.
- **Why this design:** Repositories flush but do not commit, so a service can make related writes atomic in one transaction.
- **Key idea:** Version allocation is `max(existing version) + 1`, protected by a unique `(identity, version)` constraint.
- **Verify:** Run `pytest backend/tests/integration/test_repositories.py -q` against `datagate_test`.

## Slice 2.3: Local object storage
- **What it does:** Defines a byte-oriented storage protocol and a local filesystem adapter for development.
- **Why this design:** Services depend on logical object keys, leaving the adapter replaceable by S3 later.
- **Key idea:** Resolve every key beneath the configured root before access; reject absolute paths and traversal segments.
- **Verify:** Run `pytest backend/tests/unit/test_local_storage.py -q`.

## Slice 2.4: Dataset API
- **What it does:** Registers dataset identities and accepts CSV uploads as immutable numbered versions.
- **Why this design:** Raw CSV request bodies avoid a multipart dependency; content is validated before storage and metadata is committed with the version.
- **Key idea:** SHA-256 is computed over the exact uploaded bytes, while row count comes from parsing those bytes as CSV.
- **Verify:** Start the API and `curl.exe -X POST http://127.0.0.1:8000/datasets -H "Content-Type: application/json" -d "{\"name\":\"demo\"}"`.

## Slice 2.5: Contract API
- **What it does:** Accepts validated YAML, stores the exact source and SHA-256, and serves latest or pinned versions.
- **Why this design:** Contract parsing is reused from the pure quality library; persistence adds a stored version without changing the source contract format.
- **Key idea:** The content hash is over the exact UTF-8 source, so formatting changes deliberately produce a different revision hash.
- **Verify:** POST YAML to `/contracts`, then GET `/contracts/{name}` or `/contracts/{name}/versions/{version}`.

## Slice 2.6: Persisted quality gate
- **What it does:** Evaluates an uploaded dataset version and persists the decision and every check result.
- **Why this design:** The service reads object bytes through `ObjectStorage`, then invokes the pure dataframe quality engine; one database transaction stores the run and evidence together.
- **Key idea:** Gate scoring remains `sum(weight * status credit)`; the saved run ID is the same ID returned by the gate response.
- **Verify:** POST a dataset version and contract name to `/pipeline/quality-gate`, then GET `/quality-runs/{run_id}`.

## Slice 3.1: Numeric PSI
- **What it does:** Compares a current numeric distribution with a reference using manually calculated PSI.
- **Why this design:** Reference-derived quantile buckets are explainable and comparable; no drift library hides the statistic.
- **Key idea:** `PSI = sum((current_pct - reference_pct) * ln(current_pct / reference_pct))`, with a small epsilon for empty bins.
- **Verify:** Run `pytest backend/tests/unit/test_psi.py -q`.

## Slice 3.2: KS with effect size
- **What it does:** Compares numeric samples with SciPy's two-sample KS statistic and p-value.
- **Why this design:** Large samples can make tiny distribution differences significant; the decision also requires KS statistic `D` to meet its configured effect-size floor.
- **Key idea:** KS drift is flagged when `p <= alpha AND D >= min_effect`; a high PSI can independently indicate a practically large shift.
- **Verify:** Run `pytest backend/tests/unit/test_numeric_drift.py -q` and compare the low-effect large-sample case.

## Slice 3.3: Categorical drift
- **What it does:** Measures category-distribution change with Jensen-Shannon divergence.
- **Why this design:** The union of categories preserves unseen values, and a dedicated missing bucket keeps null shifts visible.
- **Key idea:** Base-2 Jensen-Shannon divergence is the mean KL divergence to the midpoint distribution and is bounded from 0 to 1.
- **Verify:** Run `pytest backend/tests/unit/test_categorical_drift.py -q`.

## Slice 3.4: References and drift persistence
- **What it does:** Chooses an explicit pinned reference or the latest earlier version with a PASS run, then stores comparison details.
- **Why this design:** A failed or warned version cannot silently become the automatic baseline; pinned baselines remain available for controlled comparisons.
- **Key idea:** Automatic selection is the maximum prior dataset version whose persisted quality decision is `PASS`.
- **Verify:** Run `pytest backend/tests/integration/test_drift_reference.py -q`; migration tests upgrade/downgrade `datagate_test`.

## Slice 3.5: Drift scoring
- **What it does:** Adds per-column drift evidence as a weighted gate check and persists it with the quality run and drift comparison.
- **Why this design:** Drift remains a separate pure comparison library; the service reads stored bytes and supplies the drift check to the same transparent scorer.
- **Key idea:** The configured drift check receives 10 of 100 score points; with no baseline, it is explicitly marked skipped and earns its full weight.
- **Verify:** Gate a second dataset version after the first has a `PASS` run and inspect the drift item in its saved quality run.

## Slice 3.6: Drift cross-check and demo
- **What it does:** Cross-checks strong-shift detection against Evidently and demonstrates stable versus shifted inputs through the same weighted scorer.
- **Why this design:** Evidently is dev-only and independent; production behavior stays in the small, explainable drift library. The comparison tolerates different statistical tests.
- **Key idea:** Compare drifted-column share, with an absolute tolerance of 0.25 rather than expecting PSI, KS, and chi-square to return identical statistics.
- **Verify:** Run `python examples/drift_detection/run_demo.py` and `pytest backend/tests/unit/test_evidently_crosscheck.py -q`.

## Slice 4.1: Incident creation and deduplication
- **What it does:** Turns failed persisted checks into incidents and refreshes the active incident when the same dataset, contract, and check fail again.
- **Why this design:** A unique nullable active key makes deduplication atomic in PostgreSQL; terminal incidents can later release the key without losing history.
- **Key idea:** The key is `dataset_id:contract_id:check_name`; repeat observations increment `occurrence_count` and update the latest quality-run ID.
- **Verify:** Run `pytest backend/tests/integration/test_incident_engine.py -q` against `datagate_test`.

## Slice 4.2: Incident lifecycle API
- **What it does:** Lists and retrieves incidents, accepts valid status transitions, and records each transition as an audit event.
- **Why this design:** A small explicit transition table rejects invalid changes; event rows preserve who changed status and why.
- **Key idea:** `OPEN -> ACKNOWLEDGED|RESOLVED|IGNORED`; `ACKNOWLEDGED -> RESOLVED|IGNORED`; terminal states do not transition.
- **Verify:** Run `pytest backend/tests/integration/test_incident_api.py -q` and inspect the returned `events` array.

## Slice 4.3: Transactional outbox
- **What it does:** Writes failed quality-run events to Postgres in the same transaction as the run and check evidence.
- **Why this design:** The API never tries to send a message before committing; the worker can recover pending rows after a process restart.
- **Key idea:** `quality_runs`, checks, and `outbox_events` are staged on one session, so a rollback removes all three and a commit exposes all three.
- **Verify:** Run `pytest backend/tests/integration/test_outbox_queue.py -q` and inspect the blocked-run branch in the quality-gate route.

## Slice 4.4: Worker retries and dead letters
- **What it does:** Claims events with a lease, invokes a handler outside the claim transaction, then completes, retries, or dead-letters the event.
- **Why this design:** Claiming commits before handler work, so a terminated worker leaves a recoverable lease instead of holding a database lock.
- **Key idea:** Retry delay is `base_delay * 2 ** (attempt_count - 1)`; exhausted events are copied to `dead_letter_events` and marked `DEAD`.
- **Verify:** Run `pytest backend/tests/integration/test_worker_retries.py -q` and start with `python -m app.workers.worker`.

## Slice 4.5: Event idempotency
- **What it does:** Records each handled outbox idempotency key before applying incident effects.
- **Why this design:** The receipt and incident writes commit together; redelivery after a crash sees the receipt and safely skips duplicate effects.
- **Key idea:** Insert receipt with `ON CONFLICT DO NOTHING`; a conflict means the event's effect already committed.
- **Verify:** Run `pytest backend/tests/integration/test_worker_idempotency.py -q` and confirm occurrence count remains one after a replay.

## Slice 4.6: Incident notifiers
- **What it does:** Sends incident summaries to application logs and optionally a Slack incoming webhook.
- **Why this design:** Logging works without setup; Slack is opt-in through an ignored environment secret and network errors return to the outbox retry loop.
- **Key idea:** Persist generated incident IDs with the idempotency receipt so a notification retry does not recreate or recount an incident.
- **Verify:** Run `pytest backend/tests/unit/test_notifier.py -q`; set `SLACK_WEBHOOK_URL` only when testing with a real private webhook.

## Slice 4.7: Worker crash resilience
- **What it does:** Tests reclaiming an expired processing lease after an incident transaction commits but before the worker acknowledges the outbox row.
- **Why this design:** A deterministic expired-lease test exercises the same persisted state as process termination without flaky OS process timing.
- **Key idea:** The receipt and incident commit together; the replay sees the receipt, avoids duplicate incident effects, and then completes the queue event.
- **Verify:** Run `pytest backend/tests/integration/test_worker_resilience.py -q`; run the live flow with `python examples/incidents/run_demo.py` while API and worker are running.
