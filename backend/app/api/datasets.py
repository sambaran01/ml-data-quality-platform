"""Dataset identity and immutable CSV version endpoints."""

from hashlib import sha256
from io import BytesIO
from uuid import UUID

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pandas.errors import EmptyDataError, ParserError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.storage import ObjectStorage
from app.api.dependencies import get_db_session, get_object_storage
from app.auth import require_roles
from app.models import DatasetRecord, DatasetVersionRecord, DriftRunRecord
from app.repositories.records import DatasetRepository, DatasetVersionRepository
from app.schemas.datasets import (
    DatasetCreate,
    DatasetRead,
    DatasetVersionRead,
    DistributionBin,
    DistributionComparison,
)
from app.schemas.drift_runs import DriftRunRead

router = APIRouter(prefix="/datasets", tags=["datasets"])
MAX_DISTRIBUTION_ROWS = 10_000
MAX_CATEGORIES = 12


@router.get("/{dataset_id}/distribution", response_model=DistributionComparison)
def compare_distribution(
    dataset_id: UUID,
    column: str = Query(min_length=1, max_length=200),
    current_version_id: UUID | None = None,
    reference_version_id: UUID | None = None,
    bins: int = Query(default=12, ge=4, le=32),
    session: Session = Depends(get_db_session),
    storage: ObjectStorage = Depends(get_object_storage),
) -> DistributionComparison:
    """Compare one column from two stored versions using capped CSV reads."""
    dataset = DatasetRepository(session).get(dataset_id)
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    versions = sorted(dataset.versions, key=lambda item: item.version)
    current = next((item for item in versions if item.id == current_version_id), None)
    if current_version_id is not None and current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Current version not found")
    if current is None:
        current = versions[-1] if versions else None
    if current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset has no uploaded versions")
    reference = next((item for item in versions if item.id == reference_version_id), None)
    if reference_version_id is not None and reference is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reference version not found")
    if reference is None:
        reference = next(
            (item for item in reversed(versions) if item.version < current.version), None
        )

    def read_column(version: DatasetVersionRecord) -> pd.Series:
        try:
            frame = pd.read_csv(
                BytesIO(storage.get(version.storage_key)),
                usecols=[column],
                nrows=MAX_DISTRIBUTION_ROWS,
            )
        except (ValueError, EmptyDataError, ParserError, UnicodeDecodeError) as exc:
            if isinstance(exc, ValueError) and "Usecols do not match columns" in str(exc):
                raise HTTPException(
                    status.HTTP_404_NOT_FOUND, f"Column '{column}' was not found"
                ) from exc
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "Stored CSV could not be sampled"
            ) from exc
        return frame[column]

    current_values = read_column(current)
    reference_values = (
        read_column(reference) if reference is not None else pd.Series(dtype=current_values.dtype)
    )
    numeric = pd.api.types.is_numeric_dtype(current_values) and (
        reference is None or pd.api.types.is_numeric_dtype(reference_values)
    )
    output_bins: list[DistributionBin] = []
    if numeric:
        current_numeric = (
            pd.to_numeric(current_values, errors="coerce").dropna().to_numpy(dtype=float)
        )
        reference_numeric = (
            pd.to_numeric(reference_values, errors="coerce").dropna().to_numpy(dtype=float)
        )
        joined = np.concatenate((reference_numeric, current_numeric))
        low = float(joined.min()) if joined.size else 0.0
        high = float(joined.max()) if joined.size else 1.0
        if low == high:
            low, high = low - 0.5, high + 0.5
        edges = np.linspace(low, high, bins + 1)
        reference_counts = np.histogram(reference_numeric, bins=edges)[0]
        current_counts = np.histogram(current_numeric, bins=edges)[0]
        output_bins = [
            DistributionBin(
                label=f"{edges[index]:.3g} to {edges[index + 1]:.3g}",
                lower=float(edges[index]),
                upper=float(edges[index + 1]),
                reference_count=int(reference_counts[index]),
                current_count=int(current_counts[index]),
            )
            for index in range(bins)
        ]
        kind = "numeric"
        reference_count = len(reference_numeric)
        current_count = len(current_numeric)
    else:

        def category_counts(values: pd.Series) -> pd.Series:
            return values.astype("string").fillna("(missing)").value_counts()

        reference_counts = category_counts(reference_values)
        current_counts = category_counts(current_values)
        combined_counts = reference_counts.add(current_counts, fill_value=0).sort_values(
            ascending=False
        )
        labels = list(combined_counts.index)
        if len(labels) > MAX_CATEGORIES:
            selected = [label for label in labels if label != "Other"][: MAX_CATEGORIES - 1]
            grouped = [label for label in labels if label not in selected]
            reference_counts.loc["Other"] = int(
                reference_counts.reindex(grouped, fill_value=0).sum()
            )
            current_counts.loc["Other"] = int(current_counts.reindex(grouped, fill_value=0).sum())
            labels = [*selected, "Other"]
        output_bins = [
            DistributionBin(
                label=str(label),
                reference_count=int(reference_counts.get(label, 0)),
                current_count=int(current_counts.get(label, 0)),
            )
            for label in labels
        ]
        kind = "categorical"
        reference_count = int(reference_counts.sum())
        current_count = int(current_counts.sum())

    return DistributionComparison(
        column=column,
        kind=kind,
        reference_version_id=reference.id if reference is not None else None,
        current_version_id=current.id,
        reference_sample_count=reference_count,
        current_sample_count=current_count,
        truncated=(current.row_count > MAX_DISTRIBUTION_ROWS)
        or (reference is not None and reference.row_count > MAX_DISTRIBUTION_ROWS),
        bins=output_bins,
    )


@router.get("/{dataset_id}/drift-runs", response_model=list[DriftRunRead])
def list_dataset_drift_runs(
    dataset_id: UUID, session: Session = Depends(get_db_session)
) -> list[DriftRunRecord]:
    """Return saved reference comparisons for every version in a dataset."""
    if DatasetRepository(session).get(dataset_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    statement = (
        select(DriftRunRecord)
        .join(
            DatasetVersionRecord,
            DriftRunRecord.current_version_id == DatasetVersionRecord.id,
        )
        .where(DatasetVersionRecord.dataset_id == dataset_id)
        .order_by(DriftRunRecord.created_at, DriftRunRecord.id)
    )
    return list(session.scalars(statement))


@router.post("", response_model=DatasetRead, status_code=status.HTTP_201_CREATED)
def register_dataset(
    payload: DatasetCreate,
    session: Session = Depends(get_db_session),
    _user=Depends(require_roles("Admin", "Engineer")),
) -> DatasetRecord:
    """Create the stable identity to which immutable uploaded versions belong."""
    try:
        with session.begin():
            return DatasetRepository(session).add(payload.name, payload.description)
    except IntegrityError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A dataset with this name already exists"
        ) from exc


@router.get("", response_model=list[DatasetRead])
def list_datasets(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db_session),
) -> list[DatasetRecord]:
    """Return datasets in stable creation order with their versions."""
    return DatasetRepository(session).list(limit=limit, offset=offset)


@router.get("/{dataset_id}", response_model=DatasetRead)
def get_dataset(dataset_id: UUID, session: Session = Depends(get_db_session)) -> DatasetRecord:
    """Return one dataset and its recorded versions."""
    dataset = DatasetRepository(session).get(dataset_id)
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    return dataset


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: UUID,
    session: Session = Depends(get_db_session),
    storage: ObjectStorage = Depends(get_object_storage),
    _user=Depends(require_roles("Admin", "Engineer")),
) -> Response:
    """Delete a dataset and its stored files, unless a quality run references it."""
    try:
        with session.begin():
            dataset = DatasetRepository(session).get(dataset_id)
            if dataset is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
            keys = [version.storage_key for version in dataset.versions]
            DatasetRepository(session).delete(dataset_id)
    except IntegrityError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Dataset is referenced by a quality run"
        ) from exc
    for key in keys:
        storage.delete(key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{dataset_id}/versions",
    response_model=DatasetVersionRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_dataset_version(
    dataset_id: UUID,
    request: Request,
    session: Session = Depends(get_db_session),
    storage: ObjectStorage = Depends(get_object_storage),
    _user=Depends(require_roles("Admin", "Engineer")),
) -> DatasetVersionRead:
    """Validate, hash, store, and record a CSV body as a new immutable version."""
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type not in {"text/csv", "application/octet-stream"}:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Send the CSV as a raw text/csv body"
        )
    content = await request.body()
    try:
        frame = pd.read_csv(BytesIO(content))
    except (EmptyDataError, ParserError, UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Request body is not a valid CSV"
        ) from exc

    digest = sha256(content).hexdigest()
    key = f"datasets/{dataset_id}/{digest}.csv"
    object_written = False
    try:
        with session.begin():
            dataset = DatasetRepository(session).get(dataset_id)
            if dataset is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
            storage.put(key, content)
            object_written = True
            version = DatasetVersionRepository(session).add(
                dataset_id, key, digest, len(frame.index)
            )
            response = DatasetVersionRead.model_validate(version)
    except Exception:
        if object_written:
            storage.delete(key)
        raise
    return response
