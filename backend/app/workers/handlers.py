"""Handlers that translate durable events into application records."""

from collections.abc import Callable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.adapters.notifier import IncidentNotification, Notifier
from app.events.queue import QueueMessage
from app.incidents.engine import IncidentEngine
from app.models import IncidentRecord, ProcessedEventRecord, QualityRunRecord

SessionFactory = Callable[[], Session]


def handle_quality_run_failed(
    message: QueueMessage,
    session_factory: SessionFactory,
    notifier: Notifier | None = None,
) -> None:
    """Create incidents from a persisted BLOCK run; unsupported events are retried."""
    if message.event_type != "quality_run.failed":
        raise ValueError(f"unsupported outbox event type {message.event_type!r}")
    try:
        run_id = message.payload["quality_run_id"]
    except KeyError as exc:
        raise ValueError("quality_run.failed is missing quality_run_id") from exc
    notifications: list[IncidentNotification] = []
    with session_factory() as session, session.begin():
        receipt = session.scalar(
            insert(ProcessedEventRecord)
            .values(
                idempotency_key=message.idempotency_key,
                outbox_event_id=message.id,
            )
            .on_conflict_do_nothing(index_elements=[ProcessedEventRecord.idempotency_key])
            .returning(ProcessedEventRecord.idempotency_key)
        )
        if receipt is None:
            receipt = session.get(ProcessedEventRecord, message.idempotency_key)
            incident_ids = receipt.incident_ids or []
        else:
            run = session.scalar(
                select(QualityRunRecord)
                .options(selectinload(QualityRunRecord.check_results))
                .where(QualityRunRecord.id == UUID(str(run_id)))
            )
            if run is None:
                raise LookupError(f"quality run {run_id} was not found")
            incidents = IncidentEngine(session).create_for_quality_run(run)
            incident_ids = [str(incident.id) for incident in incidents]
            receipt_record = session.get(ProcessedEventRecord, message.idempotency_key)
            receipt_record.incident_ids = incident_ids

        incidents = session.scalars(
            select(IncidentRecord).where(IncidentRecord.id.in_(incident_ids))
        ).all()
        notifications = [
            IncidentNotification(
                id=incident.id,
                title=incident.title,
                description=incident.description,
                severity=incident.severity,
                status=incident.status,
                occurrence_count=incident.occurrence_count,
                latest_quality_run_id=incident.latest_quality_run_id,
            )
            for incident in incidents
        ]

    if notifier is not None:
        for notification in notifications:
            notifier.notify(notification, message.idempotency_key)
