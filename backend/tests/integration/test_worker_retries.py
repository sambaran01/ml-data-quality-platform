from uuid import uuid4

from app.models import DeadLetterRecord, OutboxEventRecord
from app.workers.processor import process_one
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker


def test_worker_retries_then_moves_exhausted_event_to_dead_letter(integration_engine) -> None:
    with Session(integration_engine) as seed:
        event = OutboxEventRecord(
            event_type="test.failure",
            payload={"value": 1},
            idempotency_key=f"test:worker:dead-letter:{uuid4()}",
            max_attempts=2,
        )
        seed.add(event)
        seed.commit()
        event_id = event.id

    factory = sessionmaker(integration_engine, expire_on_commit=False)

    def fail(_message) -> None:
        raise RuntimeError("temporary downstream failure")

    assert process_one(factory, fail, base_delay_seconds=0) == "RETRY"
    assert process_one(factory, fail, base_delay_seconds=0) == "DEAD"

    with Session(integration_engine) as inspect_session:
        event = inspect_session.get(OutboxEventRecord, event_id)
        dead = inspect_session.scalar(
            select(DeadLetterRecord).where(DeadLetterRecord.outbox_event_id == event_id)
        )
        assert event.status == "DEAD"
        assert event.attempt_count == 2
        assert "temporary downstream failure" in event.last_error
        assert dead.attempt_count == 2

    with Session(integration_engine) as cleanup:
        cleanup.delete(cleanup.get(DeadLetterRecord, dead.id))
        cleanup.delete(cleanup.get(OutboxEventRecord, event_id))
        cleanup.commit()
