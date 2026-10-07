"""Prometheus instrumentation shared by the API and outbox worker."""

from prometheus_client import Counter, Gauge, Histogram
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import IncidentRecord, OutboxEventRecord

HTTP_REQUESTS = Counter(
    "datagate_http_requests", "HTTP requests served", ("method", "path", "status")
)
HTTP_DURATION = Histogram(
    "datagate_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ("method", "path"),
)
QUALITY_RUNS = Counter("datagate_quality_runs", "Persisted quality runs", ("decision",))
QUALITY_FAILURES = Counter("datagate_quality_failures", "Blocked quality runs")
WORKER_DURATION = Histogram(
    "datagate_worker_processing_seconds", "Outbox event processing duration", ("outcome",)
)
QUEUE_DEPTH = Gauge("datagate_outbox_queue_depth", "Pending or leased outbox events")
OPEN_INCIDENTS = Gauge("datagate_open_incidents", "Incidents awaiting resolution")

for _outcome in ("COMPLETED", "RETRY", "DEAD"):
    WORKER_DURATION.labels(_outcome)


def refresh_database_gauges(session: Session) -> None:
    """Refresh gauges from persisted state so they remain truthful across processes."""
    queue_depth = session.scalar(
        select(func.count())
        .select_from(OutboxEventRecord)
        .where(OutboxEventRecord.status.in_(("PENDING", "PROCESSING")))
    )
    incident_count = session.scalar(
        select(func.count())
        .select_from(IncidentRecord)
        .where(IncidentRecord.status.in_(("OPEN", "ACKNOWLEDGED")))
    )
    QUEUE_DEPTH.set(queue_depth or 0)
    OPEN_INCIDENTS.set(incident_count or 0)
