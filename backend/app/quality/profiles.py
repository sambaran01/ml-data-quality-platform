"""Pure dataset summaries used to understand inputs before running checks."""

from typing import Literal

import pandas as pd
from pydantic import BaseModel


class NumericColumnProfile(BaseModel):
    kind: Literal["numeric"] = "numeric"
    count: int
    missing_count: int
    missing_pct: float
    mean: float | None
    std: float | None
    minimum: float | None
    maximum: float | None
    quantiles: dict[str, float]


class CategoricalColumnProfile(BaseModel):
    kind: Literal["categorical"] = "categorical"
    count: int
    missing_count: int
    missing_pct: float
    unique_count: int
    top_values: dict[str, int]


class DatasetProfile(BaseModel):
    row_count: int
    column_count: int
    duplicate_rows: int
    numeric_columns: dict[str, NumericColumnProfile]
    categorical_columns: dict[str, CategoricalColumnProfile]


def profile_dataframe(data: pd.DataFrame) -> DatasetProfile:
    """Summarize numeric and categorical columns without changing the input frame."""
    numeric: dict[str, NumericColumnProfile] = {}
    categorical: dict[str, CategoricalColumnProfile] = {}
    rows = len(data)

    for name in data.columns:
        column = data[name]
        missing_count = int(column.isna().sum())
        missing_pct = missing_count / rows * 100 if rows else 0.0
        if pd.api.types.is_numeric_dtype(column.dtype) and not pd.api.types.is_bool_dtype(
            column.dtype
        ):
            values = column.dropna().astype(float)
            quantiles = (
                values.quantile([0.25, 0.5, 0.75]) if not values.empty else pd.Series(dtype=float)
            )
            numeric[str(name)] = NumericColumnProfile(
                count=int(values.size),
                missing_count=missing_count,
                missing_pct=missing_pct,
                mean=float(values.mean()) if not values.empty else None,
                std=float(values.std(ddof=1)) if values.size > 1 else None,
                minimum=float(values.min()) if not values.empty else None,
                maximum=float(values.max()) if not values.empty else None,
                quantiles={str(q): float(value) for q, value in quantiles.items()},
            )
        else:
            counts = column.value_counts(dropna=True).head(10)
            categorical[str(name)] = CategoricalColumnProfile(
                count=int(column.notna().sum()),
                missing_count=missing_count,
                missing_pct=missing_pct,
                unique_count=int(column.nunique(dropna=True)),
                top_values={str(value): int(count) for value, count in counts.items()},
            )

    return DatasetProfile(
        row_count=rows,
        column_count=len(data.columns),
        duplicate_rows=int(data.duplicated().sum()),
        numeric_columns=numeric,
        categorical_columns=categorical,
    )
