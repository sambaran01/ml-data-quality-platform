from uuid import uuid4

from app.adapters.notifier import IncidentNotification
from app.events.queue import QueueMessage
from app.models import (
    CheckResultRecord,
    ContractRecord,
    DatasetRecord,
    DatasetVersionRecord,
    IncidentRecord,
    OutboxEventRecord,
    ProcessedEventRecord,
    QualityRunRecord,
)
from app.workers.handlers import handle_quality_run_failed
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker


def test_replayed_event_creates_one_incident_and_one_receipt(integration_engine) -> None:
    key = f"quality-run:{uuid4()}:failed"
    with Session(integration_engine) as seed:
        dataset = DatasetRecord(name=f"idempotency-{uuid4()}")
        contract = ContractRecord(
            name=f"idempotency-contract-{uuid4()}",
            version=1,
            content="contract",
            content_hash="c" * 64,
        )
        seed.add_all([dataset, contract])
        seed.flush()
        version = DatasetVersionRecord(
            dataset_id=dataset.id,
            version=1,
            storage_key="idempotency.csv",
            content_hash="b" * 64,
            row_count=1,
        )
        seed.add(version)
        seed.flush()
        run = QualityRunRecord(
            dataset_version_id=version.id,
            contract_id=contract.id,
            decision="BLOCK",
            score=40,
            reasons=["range failed"],
            check_results=[
                CheckResultRecord(
                    check_name="range",
                    status="FAIL",
                    severity="CRITICAL",
                    expected={"maximum": 10},
                    observed={"maximum": 99},
                    affected_columns=["value"],
                    message="value exceeded maximum",
                    awarded_points=0,
                    possible_points=20,
                )
            ],
        )
        seed.add(run)
        seed.flush()
        event = OutboxEventRecord(
            event_type="quality_run.failed",
            payload={"quality_run_id": str(run.id)},
            idempotency_key=key,
            status="PROCESSING",
        )
        seed.add(event)
        seed.commit()
        dataset_id = dataset.id
        contract_id = contract.id
        version_id = version.id
        run_id = run.id
        event_id = event.id
        event_type = event.event_type
        payload = event.payload

    message = QueueMessage(
        id=event_id,
        event_type=event_type,
        payload=payload,
        idempotency_key=key,
        attempt_count=1,
        max_attempts=5,
    )
    factory = sessionmaker(integration_engine, expire_on_commit=False)

    class FailsOnce:
        calls = 0

        def notify(self, _incident: IncidentNotification, _idempotency_key: str) -> None:
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("Slack is temporarily unavailable")

    notifier = FailsOnce()
    try:
        handle_quality_run_failed(message, factory, notifier)
    except RuntimeError as exc:
        assert str(exc) == "Slack is temporarily unavailable"
    else:
        raise AssertionError("first notification was expected to fail")
    handle_quality_run_failed(message, factory, notifier)
    assert notifier.calls == 2

    with Session(integration_engine) as inspect_session:
        incidents = inspect_session.scalars(
            select(IncidentRecord).where(IncidentRecord.dataset_id == dataset_id)
        ).all()
        receipt = inspect_session.get(ProcessedEventRecord, key)
        assert len(incidents) == 1
        assert incidents[0].occurrence_count == 1
        assert receipt.outbox_event_id == event_id
        incident_id = incidents[0].id

    with Session(integration_engine) as cleanup:
        cleanup.delete(cleanup.get(IncidentRecord, incident_id))
        cleanup.delete(cleanup.get(ProcessedEventRecord, key))
        cleanup.delete(cleanup.get(QualityRunRecord, run_id))
        cleanup.delete(cleanup.get(DatasetVersionRecord, version_id))
        cleanup.delete(cleanup.get(ContractRecord, contract_id))
        cleanup.delete(cleanup.get(DatasetRecord, dataset_id))
        cleanup.delete(cleanup.get(OutboxEventRecord, event_id))
        cleanup.commit()
