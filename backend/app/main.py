"""HTTP application entry point."""

import logging
from time import perf_counter
from uuid import UUID, uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api.auth import router as auth_router
from app.api.contracts import router as contracts_router
from app.api.dashboard import router as dashboard_router
from app.api.datasets import router as datasets_router
from app.api.incidents import router as incidents_router
from app.api.quality_runs import router as quality_runs_router
from app.core.database import get_session_factory
from app.core.log_context import request_id_context, run_id_context
from app.core.logging import configure_json_logging
from app.metrics import HTTP_DURATION, HTTP_REQUESTS, refresh_database_gauges

configure_json_logging()
logger = logging.getLogger(__name__)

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
    """Measure requests and attach bounded correlation IDs to logs and responses."""
    started = perf_counter()
    status_code = 500
    try:
        request_id = str(UUID(request.headers.get("X-Request-ID", "")))
    except ValueError:
        request_id = str(uuid4())
    request_token = request_id_context.set(request_id)
    run_token = run_id_context.set("-")
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        if path != "/metrics":
            HTTP_DURATION.labels(request.method, path).observe(perf_counter() - started)
            HTTP_REQUESTS.labels(request.method, path, str(status_code)).inc()
        logger.info(
            "request completed",
            extra={
                "request_id": request_id,
                "http_method": request.method,
                "http_path": path,
                "status_code": status_code,
            },
        )
        run_id_context.reset(run_token)
        request_id_context.reset(request_token)


app.include_router(dashboard_router)
app.include_router(auth_router)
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
