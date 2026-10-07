"""Handlers that translate durable events into application records."""

from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.events.queue import QueueMessage
from app.incidents.engine import IncidentEngine
from app.models import QualityRunRecord

SessionFactory = Callable[[], Session]


def handle_quality_run_failed(message: QueueMessage, session_factory: SessionFactory) -> None:
    """Create incidents from a persisted BLOCK run; unsupported events are retried."""
    if message.event_type != "quality_run.failed":
        raise ValueError(f"unsupported outbox event type {message.event_type!r}")
    try:
        run_id = message.payload["quality_run_id"]
    except KeyError as exc:
        raise ValueError("quality_run.failed is missing quality_run_id") from exc
    with session_factory() as session, session.begin():
        run = session.scalar(
            select(QualityRunRecord)
            .options(selectinload(QualityRunRecord.check_results))
            .where(QualityRunRecord.id == run_id)
        )
        if run is None:
            raise LookupError(f"quality run {run_id} was not found")
        IncidentEngine(session).create_for_quality_run(run)
