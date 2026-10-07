"""Dataset identity and immutable CSV version endpoints."""

from hashlib import sha256
from io import BytesIO
from uuid import UUID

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
from app.schemas.datasets import DatasetCreate, DatasetRead, DatasetVersionRead
from app.schemas.drift_runs import DriftRunRead

router = APIRouter(prefix="/datasets", tags=["datasets"])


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
