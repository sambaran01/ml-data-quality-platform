"""Message queue boundary and PostgreSQL transactional outbox adapter."""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import OutboxEventRecord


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
            "available_at": datetime.now(UTC),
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
