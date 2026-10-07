from datetime import timedelta
from uuid import uuid4

from app.events.queue import PostgresOutboxQueue
from app.models import (
    CheckResultRecord,
    ContractRecord,
    DatasetRecord,
    DatasetVersionRecord,
    DeadLetterRecord,
    IncidentRecord,
    OutboxEventRecord,
    ProcessedEventRecord,
    QualityRunRecord,
)
from app.workers.handlers import handle_quality_run_failed
from app.workers.processor import process_one
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker


def test_crash_after_incident_commit_recovers_without_duplicate_effects(integration_engine) -> None:
    key = f"crash-recovery:{uuid4()}"
    with Session(integration_engine) as seed:
        dataset = DatasetRecord(name=f"crash-recovery-{uuid4()}")
        contract = ContractRecord(
            name=f"crash-recovery-contract-{uuid4()}",
            version=1,
            content="contract",
            content_hash="9" * 64,
        )
        seed.add_all([dataset, contract])
        seed.flush()
        version = DatasetVersionRecord(
            dataset_id=dataset.id,
            version=1,
            storage_key="crash-recovery.csv",
            content_hash="8" * 64,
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
            max_attempts=3,
        )
        seed.add(event)
        seed.commit()
        dataset_id, contract_id, version_id, run_id, event_id = (
            dataset.id,
            contract.id,
            version.id,
            run.id,
            event.id,
        )

    factory = sessionmaker(integration_engine, expire_on_commit=False)
    with factory() as claim_session, claim_session.begin():
        claimed = PostgresOutboxQueue(claim_session).claim_next(lease=timedelta(seconds=60))
    assert claimed is not None

    # Simulate death after the handler committed its incident and receipt, before queue ack.
    handle_quality_run_failed(claimed, factory)
    with factory() as lease_session, lease_session.begin():
        lease_session.execute(
            update(OutboxEventRecord)
            .where(OutboxEventRecord.id == event_id)
            .values(locked_at=func.now() - timedelta(seconds=120))
        )

    assert (
        process_one(
            factory,
            lambda message: handle_quality_run_failed(message, factory),
            lease_seconds=60,
        )
        == "COMPLETED"
    )

    with Session(integration_engine) as inspect_session:
        incidents = inspect_session.scalars(
            select(IncidentRecord).where(IncidentRecord.dataset_id == dataset_id)
        ).all()
        event_record = inspect_session.get(OutboxEventRecord, event_id)
        receipts = inspect_session.scalars(
            select(ProcessedEventRecord).where(ProcessedEventRecord.outbox_event_id == event_id)
        ).all()
        assert len(incidents) == 1
        assert incidents[0].occurrence_count == 1
        assert event_record.status == "COMPLETED"
        assert event_record.attempt_count == 2
        assert len(receipts) == 1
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


def test_repeated_worker_deaths_exhaust_lease_attempts_into_dead_letter(
    integration_engine,
) -> None:
    key = f"crash-exhaustion:{uuid4()}"
    with Session(integration_engine) as seed:
        event = OutboxEventRecord(
            event_type="test.abandoned",
            payload={"value": 1},
            idempotency_key=key,
            status="PROCESSING",
            attempt_count=1,
            max_attempts=1,
            locked_at=func.now() - timedelta(seconds=120),
        )
        seed.add(event)
        seed.commit()
        event_id = event.id

    with Session(integration_engine) as claimant, claimant.begin():
        assert PostgresOutboxQueue(claimant).claim_next(lease=timedelta(seconds=60)) is None

    with Session(integration_engine) as inspect_session:
        event = inspect_session.get(OutboxEventRecord, event_id)
        dead = inspect_session.scalar(
            select(DeadLetterRecord).where(DeadLetterRecord.outbox_event_id == event_id)
        )
        assert event.status == "DEAD"
        assert event.attempt_count == 1
        assert dead.last_error == "worker lease expired after maximum attempts"

    with Session(integration_engine) as cleanup:
        cleanup.delete(cleanup.get(DeadLetterRecord, dead.id))
        cleanup.delete(cleanup.get(OutboxEventRecord, event_id))
        cleanup.commit()


def test_blocked_gate_outbox_worker_creates_queryable_incident(
    committed_api_client, integration_engine
) -> None:
    client = committed_api_client
    dataset = client.post("/datasets", json={"name": f"e2e-incident-{uuid4()}"}).json()
    contract_name = f"e2e-contract-{uuid4()}"
    contract_source = (
        f"name: {contract_name}\nversion: 1\nmin_rows: 2\ncolumns:\n"
        "  id:\n    type: integer\n    nullable: false\n"
        "  value:\n    type: number\n    nullable: false\n    minimum: 0\n    maximum: 10\n"
    )
    contract = client.post(
        "/contracts", content=contract_source, headers={"content-type": "application/yaml"}
    ).json()
    version = client.post(
        f"/datasets/{dataset['id']}/versions",
        content=b"id,value\n1,99\n2,3\n",
        headers={"content-type": "text/csv"},
    ).json()
    gate = client.post(
        "/pipeline/quality-gate",
        json={"dataset_version_id": version["id"], "contract_name": contract_name},
    ).json()
    assert gate["decision"] == "BLOCK"

    factory = sessionmaker(integration_engine, expire_on_commit=False)
    assert (
        process_one(
            factory,
            lambda message: handle_quality_run_failed(message, factory),
            base_delay_seconds=0,
        )
        == "COMPLETED"
    )
    incidents = client.get("/incidents").json()
    incident = next(item for item in incidents if item["latest_quality_run_id"] == gate["run_id"])
    assert incident["check_name"] == "range"
    assert incident["severity"] == "CRITICAL"

    with Session(integration_engine) as cleanup:
        cleanup.delete(cleanup.get(IncidentRecord, incident["id"]))
        receipt = cleanup.scalar(
            select(ProcessedEventRecord).where(
                ProcessedEventRecord.idempotency_key == f"quality-run:{gate['run_id']}:failed"
            )
        )
        outbox = cleanup.get(OutboxEventRecord, receipt.outbox_event_id)
        run = cleanup.get(QualityRunRecord, gate["run_id"])
        version_record = cleanup.get(DatasetVersionRecord, version["id"])
        contract_record = cleanup.get(ContractRecord, contract["id"])
        dataset_record = cleanup.get(DatasetRecord, dataset["id"])
        cleanup.delete(receipt)
        cleanup.flush()
        cleanup.delete(run)
        cleanup.flush()
        cleanup.delete(version_record)
        cleanup.flush()
        cleanup.delete(contract_record)
        cleanup.delete(dataset_record)
        cleanup.delete(outbox)
        cleanup.commit()
