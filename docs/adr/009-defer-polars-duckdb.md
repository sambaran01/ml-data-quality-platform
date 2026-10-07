# ADR-009: Defer Polars and DuckDB

- **Status:** Accepted
- **Date:** 2026-10-07
- **Decision drivers:** Slice 6.5 benchmark results only

## Context

The pandas quality engine processed the deterministic four-column benchmark at 10K, 100K, and 1M rows. The one-million-row run took 0.609 seconds at 1,640,713 rows/second and 193.6 MiB peak process RSS. Total latency grew from 0.064 seconds at 100K to 0.609 seconds at 1M. Duplicate-row detection was the slowest individual check at 1M.

These figures measure the existing pandas implementation on one Windows development machine. They exclude generation, CSV I/O, drift comparison, API overhead, and persistence. Neither Polars nor DuckDB was benchmarked, so these numbers do not show that either alternative would be faster or slower.

## Decision

Keep pandas for the current quality-engine workload. Do not add Polars or DuckDB now: the measured one-million-row run completes in under one second with under 200 MiB peak RSS, and no measured engine throughput or memory limit requires an alternative. Treat duplicate detection as the current optimization target if future workloads make these baseline numbers insufficient.

## Consequences

- No runtime dependency or second dataframe/query execution path is introduced.
- The existing pandas benchmark remains the baseline; repeat it on representative deployment hardware before drawing broader capacity conclusions.
- Reconsider this decision only after a comparable benchmark measures an actual unmet latency or memory target. Such a future comparison must run the same fixtures and checks against the candidate engine.
