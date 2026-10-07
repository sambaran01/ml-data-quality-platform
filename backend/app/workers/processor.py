"""Lease and dispatch one outbox event with bounded retry and dead lettering."""

import logging
from collections.abc import Callable
from datetime import timedelta
from time import perf_counter

from sqlalchemy.orm import Session, sessionmaker

from app.events.queue import PostgresOutboxQueue, QueueMessage
from app.metrics import WORKER_DURATION

logger = logging.getLogger(__name__)
EventHandler = Callable[[QueueMessage], None]


def process_one(
    session_factory: sessionmaker[Session],
    handler: EventHandler,
    *,
    lease_seconds: float = 60,
    base_delay_seconds: float = 1,
) -> str:
    """Claim, run, and acknowledge one event; leave leases recoverable after a crash."""
    with session_factory() as session, session.begin():
        message = PostgresOutboxQueue(session).claim_next(lease=timedelta(seconds=lease_seconds))
    if message is None:
        return "EMPTY"

    started = perf_counter()
    try:
        handler(message)
    except Exception as error:
        with session_factory() as session, session.begin():
            dead = PostgresOutboxQueue(session).retry_or_dead_letter(
                message.id,
                f"{type(error).__name__}: {error}",
                base_delay=base_delay_seconds,
            )
        logger.exception("outbox event %s failed on attempt %s", message.id, message.attempt_count)
        outcome = "DEAD" if dead else "RETRY"
        WORKER_DURATION.labels(outcome).observe(perf_counter() - started)
        return outcome

    with session_factory() as session, session.begin():
        PostgresOutboxQueue(session).mark_completed(message.id)
    WORKER_DURATION.labels("COMPLETED").observe(perf_counter() - started)
    return "COMPLETED"
