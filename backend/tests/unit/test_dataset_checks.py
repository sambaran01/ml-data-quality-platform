import pandas as pd
from app.quality.contracts import ColumnContract
from app.quality.dataset_checks import (
    CategoricalCheck,
    DuplicateCheck,
    RowCountCheck,
    UniquenessCheck,
)


def test_categorical_check_warns_for_unlisted_categories(
    frame_loader, contract, quality_config
) -> None:
    result = CategoricalCheck().run(frame_loader("corrupted"), contract, quality_config)

    assert result.status == "WARN"
    assert result.affected_columns == ["country"]


def test_duplicate_check_detects_repeated_records(frame_loader, contract, quality_config) -> None:
    result = DuplicateCheck().run(frame_loader("duplicates"), contract, quality_config)

    assert result.status == "FAIL"
    assert result.severity == "CRITICAL"


def test_duplicate_check_does_not_treat_missing_values_as_equal(contract, quality_config) -> None:
    incomplete = pd.DataFrame({"age": [18, 18], "income": [None, None]})

    result = DuplicateCheck().run(incomplete, contract, quality_config)

    assert result.status == "PASS"
    assert result.observed["incomplete_rows_excluded"] == 2


def test_uniqueness_check_checks_only_declared_columns(
    frame_loader, contract, quality_config
) -> None:
    contract.columns["age"] = ColumnContract(type="integer", unique=True)

    result = UniquenessCheck().run(frame_loader("normal"), contract, quality_config)

    assert result.status == "FAIL"
    assert result.affected_columns == ["age"]


def test_row_count_check_uses_contract_bounds(frame_loader, contract, quality_config) -> None:
    contract.min_rows = 2500

    result = RowCountCheck().run(frame_loader("normal"), contract, quality_config)

    assert result.status == "FAIL"
    assert result.observed == 2000
