from uuid import uuid4

from app.incidents.engine import IncidentEngine
from app.models import CheckResultRecord, ContractRecord, DatasetRecord, QualityRunRecord
from app.repositories.records import DatasetVersionRepository
from sqlalchemy import select


def test_repeated_failed_runs_refresh_one_active_incident(db_session) -> None:
    dataset = DatasetRecord(name=f"incident-{uuid4()}")
    contract = ContractRecord(
        name=f"incident-contract-{uuid4()}",
        version=1,
        content="contract",
        content_hash="f" * 64,
    )
    db_session.add_all([dataset, contract])
    db_session.flush()
    version = DatasetVersionRepository(db_session).add(dataset.id, "incident.csv", "a" * 64, 1)

    def failed_run() -> QualityRunRecord:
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
        db_session.add(run)
        db_session.flush()
        return run

    engine = IncidentEngine(db_session)
    first = failed_run()
    incident = engine.create_for_quality_run(first)[0]
    repeated = failed_run()
    refreshed = engine.create_for_quality_run(repeated)[0]

    assert refreshed.id == incident.id
    assert refreshed.first_quality_run_id == first.id
    assert refreshed.latest_quality_run_id == repeated.id
    assert refreshed.occurrence_count == 2
    assert (
        len(
            db_session.scalars(
                select(type(incident)).where(
                    type(incident).active_dedup_key == incident.active_dedup_key
                )
            ).all()
        )
        == 1
    )
