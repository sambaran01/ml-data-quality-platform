from app.models import CheckResultRecord
from app.repositories.records import (
    ContractRepository,
    DatasetRepository,
    DatasetVersionRepository,
    QualityRunRepository,
)


def test_dataset_repository_versions_and_cascading_delete(db_session) -> None:
    datasets = DatasetRepository(db_session)
    versions = DatasetVersionRepository(db_session)
    dataset = datasets.add("repository-test-dataset")

    first = versions.add(dataset.id, "datasets/a.csv", "a" * 64, 4)
    second = versions.add(dataset.id, "datasets/b.csv", "b" * 64, 5)

    assert [record.version for record in versions.list_for_dataset(dataset.id)] == [1, 2]
    assert datasets.get(dataset.id) is dataset
    assert datasets.delete(dataset.id)
    assert versions.get(first.id) is None
    assert versions.get(second.id) is None
    assert not datasets.delete(dataset.id)


def test_contract_and_quality_run_records_round_trip(db_session) -> None:
    dataset = DatasetRepository(db_session).add("repository-run-dataset")
    version = DatasetVersionRepository(db_session).add(dataset.id, "datasets/run.csv", "c" * 64, 2)
    contracts = ContractRepository(db_session)
    contract_v1 = contracts.add("repository-contract", "name: repository-contract", "d" * 64)
    contract_v2 = contracts.add("repository-contract", "name: repository-contract", "e" * 64)

    assert (contract_v1.version, contract_v2.version) == (1, 2)
    assert contracts.latest("repository-contract").id == contract_v2.id
    assert contracts.get_version("repository-contract", 1).content_hash == "d" * 64

    result = CheckResultRecord(
        check_name="schema",
        status="PASS",
        severity="low",
        expected={"columns": 1},
        observed={"columns": 1},
        affected_columns=["value"],
        message="Schema matches.",
        awarded_points=5,
        possible_points=5,
    )
    runs = QualityRunRepository(db_session)
    run = runs.add(version.id, contract_v2.id, "PASS", 100, ["all checks passed"], [result])
    loaded = runs.get(run.id)

    assert loaded is not None
    assert loaded.score == 100
    assert loaded.check_results[0].observed == {"columns": 1}
    assert runs.list()[0].id == run.id
