from uuid import uuid4

from app.models import (
    ContractRecord,
    DatasetRecord,
    DatasetVersionRecord,
    IncidentRecord,
    QualityRunRecord,
)
from sqlalchemy.orm import Session


def test_incident_lifecycle_api_records_events_and_rejects_invalid_transitions(
    committed_api_client, integration_engine
) -> None:
    api_client = committed_api_client
    dataset = DatasetRecord(name=f"incident-api-{uuid4()}")
    contract = ContractRecord(
        name=f"incident-api-contract-{uuid4()}",
        version=1,
        content="contract",
        content_hash="e" * 64,
    )
    with Session(integration_engine) as seed:
        seed.add_all([dataset, contract])
        seed.flush()
        version = DatasetVersionRecord(
            dataset_id=dataset.id,
            version=1,
            storage_key="api/test.csv",
            content_hash="d" * 64,
            row_count=1,
        )
        seed.add(version)
        seed.flush()
        run = QualityRunRecord(
            dataset_version_id=version.id,
            contract_id=contract.id,
            decision="BLOCK",
            score=40,
            reasons=[],
        )
        seed.add(run)
        seed.flush()
        incident = IncidentRecord(
            dataset_id=dataset.id,
            contract_id=contract.id,
            first_quality_run_id=run.id,
            latest_quality_run_id=run.id,
            check_name="range",
            title="range failed",
            description="range exceeded",
            severity="CRITICAL",
            status="OPEN",
            occurrence_count=1,
            active_dedup_key=f"{dataset.id}:{contract.id}:range",
        )
        seed.add(incident)
        seed.commit()
        incident_id = incident.id
        dataset_id = dataset.id
        contract_id = contract.id
        version_id = version.id
        run_id = run.id

    detail = api_client.get(f"/incidents/{incident_id}")
    assert detail.status_code == 200
    assert detail.json()["dataset_id"] == str(dataset_id)
    assert detail.json()["events"] == []

    acknowledged = api_client.post(
        f"/incidents/{incident_id}/transitions",
        json={"to_status": "ACKNOWLEDGED", "actor": "tester", "reason": "investigating"},
    )
    assert acknowledged.status_code == 200
    assert acknowledged.json()["status"] == "ACKNOWLEDGED"
    assert acknowledged.json()["events"][0]["from_status"] == "OPEN"

    invalid = api_client.post(
        f"/incidents/{incident_id}/transitions", json={"to_status": "ACKNOWLEDGED"}
    )
    assert invalid.status_code == 409
    resolved = api_client.post(
        f"/incidents/{incident_id}/transitions", json={"to_status": "RESOLVED"}
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"
    assert len(resolved.json()["events"]) == 2
    assert (
        api_client.post(
            f"/incidents/{incident_id}/transitions", json={"to_status": "IGNORED"}
        ).status_code
        == 409
    )

    listed = api_client.get("/incidents")
    assert listed.status_code == 200
    assert any(item["id"] == str(incident_id) for item in listed.json())

    with Session(integration_engine) as cleanup:
        cleanup.delete(cleanup.get(IncidentRecord, incident_id))
        cleanup.delete(cleanup.get(QualityRunRecord, run_id))
        cleanup.delete(cleanup.get(DatasetVersionRecord, version_id))
        cleanup.delete(cleanup.get(ContractRecord, contract_id))
        cleanup.delete(cleanup.get(DatasetRecord, dataset_id))
        cleanup.commit()
