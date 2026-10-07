"""Choose a same-dataset baseline for drift comparisons."""

from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import DatasetVersionRecord, QualityRunRecord


def select_reference_version(
    session: Session,
    current_version_id: UUID,
    pinned_reference_version_id: UUID | None = None,
) -> DatasetVersionRecord | None:
    """Prefer a valid pinned baseline; otherwise choose the latest earlier healthy version."""
    current = session.get(DatasetVersionRecord, current_version_id)
    if current is None:
        raise LookupError("Current dataset version not found")

    if pinned_reference_version_id is not None:
        pinned = session.get(DatasetVersionRecord, pinned_reference_version_id)
        if pinned is None:
            raise LookupError("Pinned reference version not found")
        if pinned.dataset_id != current.dataset_id:
            raise ValueError("Pinned reference must belong to the same dataset")
        if pinned.id == current.id:
            raise ValueError("A dataset version cannot be its own reference")
        return pinned

    healthy_run_exists = exists(
        select(QualityRunRecord.id).where(
            QualityRunRecord.dataset_version_id == DatasetVersionRecord.id,
            QualityRunRecord.decision == "PASS",
        )
    )
    statement = (
        select(DatasetVersionRecord)
        .where(
            DatasetVersionRecord.dataset_id == current.dataset_id,
            DatasetVersionRecord.id != current.id,
            DatasetVersionRecord.version < current.version,
            healthy_run_exists,
        )
        .order_by(DatasetVersionRecord.version.desc())
        .limit(1)
    )
    return session.scalar(statement)
