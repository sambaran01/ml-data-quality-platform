"""HTTP application entry point."""

from time import perf_counter

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api.contracts import router as contracts_router
from app.api.dashboard import router as dashboard_router
from app.api.datasets import router as datasets_router
from app.api.incidents import router as incidents_router
from app.api.quality_runs import router as quality_runs_router
from app.core.database import get_session_factory
from app.metrics import HTTP_DURATION, HTTP_REQUESTS, refresh_database_gauges

app = FastAPI(title="ML Data Quality Gate")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key"],
)


@app.middleware("http")
async def collect_http_metrics(request: Request, call_next):
    """Measure requests with route templates to avoid unbounded path labels."""
    started = perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        if path != "/metrics":
            HTTP_DURATION.labels(request.method, path).observe(perf_counter() - started)
            HTTP_REQUESTS.labels(request.method, path, str(status_code)).inc()


app.include_router(dashboard_router)
app.include_router(datasets_router)
app.include_router(contracts_router)
app.include_router(quality_runs_router)
app.include_router(incidents_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the API process is ready to serve requests."""
    return {"status": "healthy"}


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    """Expose Prometheus metrics and refresh persisted-state gauges."""
    with get_session_factory()() as session:
        refresh_database_gauges(session)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
