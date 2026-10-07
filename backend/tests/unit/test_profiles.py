import pandas as pd
import pytest
from app.quality.profiles import profile_dataframe


def test_profile_uses_hand_computed_column_and_dataset_statistics() -> None:
    data = pd.DataFrame({"measurement": [1.0, 2.0, None], "group": ["a", "a", "b"]})

    profile = profile_dataframe(data)

    assert profile.row_count == 3
    assert profile.column_count == 2
    numeric = profile.numeric_columns["measurement"]
    assert numeric.count == 2
    assert numeric.missing_count == 1
    assert numeric.missing_pct == pytest.approx(100 / 3)
    assert numeric.mean == pytest.approx(1.5)
    assert numeric.std == pytest.approx(2**-0.5)
    assert numeric.minimum == 1
    assert numeric.maximum == 2
    assert numeric.quantiles["0.5"] == pytest.approx(1.5)
    categorical = profile.categorical_columns["group"]
    assert categorical.unique_count == 2
    assert categorical.top_values["a"] == 2


def test_profile_counts_duplicate_rows_and_handles_empty_input() -> None:
    profile = profile_dataframe(pd.DataFrame({"value": [1, 1]}))
    empty = profile_dataframe(pd.DataFrame({"value": pd.Series(dtype="float64")}))

    assert profile.duplicate_rows == 1
    assert empty.row_count == 0
    assert empty.numeric_columns["value"].mean is None
    assert empty.numeric_columns["value"].missing_pct == 0
