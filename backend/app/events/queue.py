"""Message queue boundary and PostgreSQL transactional outbox adapter."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import DeadLetterRecord, OutboxEventRecord


@dataclass(frozen=True)
class QueueMessage:
    """Detached event data safe to pass from the claim transaction to a handler."""

    id: UUID
    event_type: str
    payload: dict[str, object]
    idempotency_key: str
    attempt_count: int
    max_attempts: int


class MessageQueue(Protocol):
    """Queue interface used by transactional application services."""

    def enqueue(
        self,
        event_type: str,
        payload: Mapping[str, object],
        idempotency_key: str,
        *,
        max_attempts: int = 5,
    ) -> OutboxEventRecord: ...

    def claim_next(self, *, lease: timedelta) -> QueueMessage | None: ...

    def mark_completed(self, event_id: UUID) -> None: ...

    def retry_or_dead_letter(self, event_id: UUID, error: str, *, base_delay: float) -> bool: ...


class PostgresOutboxQueue:
    """Stage an event in the caller's transaction so data and intent commit together."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def enqueue(
        self,
        event_type: str,
        payload: Mapping[str, object],
        idempotency_key: str,
        *,
        max_attempts: int = 5,
    ) -> OutboxEventRecord:
        """Insert an event once without committing the request-owned transaction."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least one")
        values = {
            "event_type": event_type,
            "payload": dict(payload),
            "idempotency_key": idempotency_key,
            "max_attempts": max_attempts,
        }
        inserted = self.session.scalars(
            insert(OutboxEventRecord)
            .values(**values)
            .on_conflict_do_nothing(index_elements=[OutboxEventRecord.idempotency_key])
            .returning(OutboxEventRecord)
        ).one_or_none()
        if inserted is not None:
            return inserted
        existing = self.session.scalar(
            select(OutboxEventRecord).where(OutboxEventRecord.idempotency_key == idempotency_key)
        )
        if existing is None:
            raise RuntimeError(
                "outbox insert conflicted but the existing event could not be loaded"
            )
        return existing

    def get(self, event_id: UUID) -> OutboxEventRecord | None:
        """Fetch one event for inspection and integration tests."""
        return self.session.get(OutboxEventRecord, event_id)

    def claim_next(self, *, lease: timedelta) -> QueueMessage | None:
        """Claim the oldest eligible row without blocking another worker."""
        event = self.session.scalar(
            select(OutboxEventRecord)
            .where(
                or_(
                    (OutboxEventRecord.status == "PENDING")
                    & (OutboxEventRecord.available_at <= func.now()),
                    (OutboxEventRecord.status == "PROCESSING")
                    & (OutboxEventRecord.locked_at <= func.now() - lease),
                )
            )
            .order_by(OutboxEventRecord.created_at, OutboxEventRecord.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if event is None:
            return None
        if event.status == "PROCESSING" and event.attempt_count >= event.max_attempts:
            event.status = "DEAD"
            event.locked_at = None
            event.last_error = "worker lease expired after maximum attempts"
            self.session.add(
                DeadLetterRecord(
                    outbox_event_id=event.id,
                    event_type=event.event_type,
                    payload=event.payload,
                    attempt_count=event.attempt_count,
                    last_error=event.last_error,
                )
            )
            self.session.flush()
            return None
        event.status = "PROCESSING"
        event.locked_at = func.now()
        event.attempt_count += 1
        self.session.flush()
        return QueueMessage(
            id=event.id,
            event_type=event.event_type,
            payload=dict(event.payload),
            idempotency_key=event.idempotency_key,
            attempt_count=event.attempt_count,
            max_attempts=event.max_attempts,
        )

    def mark_completed(self, event_id: UUID) -> None:
        """Acknowledge a successfully handled event."""
        event = self.session.get(OutboxEventRecord, event_id)
        if event is None:
            raise LookupError(f"outbox event {event_id} was not found")
        event.status = "COMPLETED"
        event.locked_at = None
        event.completed_at = func.now()
        event.last_error = None

    def retry_or_dead_letter(self, event_id: UUID, error: str, *, base_delay: float) -> bool:
        """Schedule exponential retry, or atomically move exhausted work to dead letters."""
        event = self.session.get(OutboxEventRecord, event_id)
        if event is None:
            raise LookupError(f"outbox event {event_id} was not found")
        event.last_error = error[:4000]
        event.locked_at = None
        if event.attempt_count >= event.max_attempts:
            event.status = "DEAD"
            self.session.add(
                DeadLetterRecord(
                    outbox_event_id=event.id,
                    event_type=event.event_type,
                    payload=event.payload,
                    attempt_count=event.attempt_count,
                    last_error=event.last_error,
                )
            )
            return True
        event.status = "PENDING"
        delay = base_delay * 2 ** (event.attempt_count - 1)
        event.available_at = func.now() + func.make_interval(0, 0, 0, 0, 0, 0, delay)
        return False
