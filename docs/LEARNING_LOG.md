# Learning log

## 5.1 Frontend foundation
- **What it does:** Creates a React + TypeScript application shell and typed HTTP client for the platform's persisted API resources.
- **Why this design:** The UI consumes explicit request/response types and keeps transport error handling in one place; a generated OpenAPI client was deferred to avoid introducing a code-generation step.
- **Key idea:** API payload types mirror the backend's snake_case JSON contract; `request<T>` centralizes base URL, status checks, and JSON parsing.
- **Verify it yourself:** `cd frontend; npm run typecheck && npm run build`.
