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
