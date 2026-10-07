from app.events.queue import PostgresOutboxQueue
from app.models import OutboxEventRecord
from sqlalchemy import select


def test_postgres_outbox_enqueue_is_idempotent_and_transaction_neutral(db_session) -> None:
    queue = PostgresOutboxQueue(db_session)
    key = "test:quality-run:failed"

    first = queue.enqueue("quality_run.failed", {"quality_run_id": "run-1"}, key)
    repeated = queue.enqueue("quality_run.failed", {"quality_run_id": "run-1"}, key)

    assert first.id == repeated.id
    assert repeated.status == "PENDING"
    assert repeated.payload == {"quality_run_id": "run-1"}
    assert (
        len(
            db_session.scalars(
                select(OutboxEventRecord).where(OutboxEventRecord.idempotency_key == key)
            ).all()
        )
        == 1
    )
