from uuid import uuid4

import pytest
from app.drift.reference import select_reference_version
from app.models import ContractRecord, DatasetRecord, QualityRunRecord
from app.repositories.records import DatasetVersionRepository, DriftRunRepository
from sqlalchemy.orm import Session


def test_reference_prefers_latest_prior_version_with_passing_run(db_session: Session) -> None:
    dataset = DatasetRecord(name=f"drift-reference-{uuid4()}")
    contract = ContractRecord(
        name=f"drift-reference-contract-{uuid4()}",
        version=1,
        content="name: reference\nversion: 1\ncolumns:\n  x:\n    type: number",
        content_hash="a" * 64,
    )
    db_session.add_all([dataset, contract])
    db_session.flush()
    versions = DatasetVersionRepository(db_session)
    first = versions.add(dataset.id, "ref/1.csv", "1" * 64, 2)
    second = versions.add(dataset.id, "ref/2.csv", "2" * 64, 2)
    current = versions.add(dataset.id, "ref/3.csv", "3" * 64, 2)
    db_session.add_all(
        [
            QualityRunRecord(
                dataset_version_id=first.id,
                contract_id=contract.id,
                decision="PASS",
                score=100,
                reasons=[],
            ),
            QualityRunRecord(
                dataset_version_id=second.id,
                contract_id=contract.id,
                decision="BLOCK",
                score=40,
                reasons=[],
            ),
        ]
    )
    db_session.flush()

    assert select_reference_version(db_session, current.id).id == first.id
    assert select_reference_version(db_session, current.id, second.id).id == second.id

    persisted = DriftRunRepository(db_session).add(
        first.id, current.id, True, [{"column": "age", "psi": 0.8}]
    )
    loaded = DriftRunRepository(db_session).get(persisted.id)
    assert loaded.details == [{"column": "age", "psi": 0.8}]
    assert loaded.drift_detected


def test_reference_rejects_cross_dataset_or_self_reference(db_session: Session) -> None:
    first_dataset = DatasetRecord(name=f"drift-a-{uuid4()}")
    second_dataset = DatasetRecord(name=f"drift-b-{uuid4()}")
    db_session.add_all([first_dataset, second_dataset])
    db_session.flush()
    versions = DatasetVersionRepository(db_session)
    current = versions.add(first_dataset.id, "a/current.csv", "a" * 64, 1)
    other = versions.add(second_dataset.id, "b/reference.csv", "b" * 64, 1)

    with pytest.raises(ValueError, match="same dataset"):
        select_reference_version(db_session, current.id, other.id)
    with pytest.raises(ValueError, match="own reference"):
        select_reference_version(db_session, current.id, current.id)
