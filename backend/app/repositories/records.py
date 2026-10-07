"""Small transaction-neutral repositories for persisted platform records."""

from collections.abc import Sequence
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    CheckResultRecord,
    ContractRecord,
    DatasetRecord,
    DatasetVersionRecord,
    DriftRunRecord,
    QualityRunRecord,
)


class DatasetRepository:
    """Read and stage changes to dataset identities."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, name: str, description: str | None = None) -> DatasetRecord:
        record = DatasetRecord(name=name, description=description)
        self.session.add(record)
        self.session.flush()
        return record

    def get(self, dataset_id: UUID) -> DatasetRecord | None:
        return self.session.get(DatasetRecord, dataset_id)

    def list(self, *, limit: int = 100, offset: int = 0) -> list[DatasetRecord]:
        statement = select(DatasetRecord).order_by(DatasetRecord.created_at, DatasetRecord.id)
        return list(self.session.scalars(statement.limit(limit).offset(offset)))

    def delete(self, dataset_id: UUID) -> bool:
        record = self.get(dataset_id)
        if record is None:
            return False
        self.session.delete(record)
        self.session.flush()
        return True


class DatasetVersionRepository:
    """Create immutable versions with monotonically increasing per-dataset numbers."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(
        self, dataset_id: UUID, storage_key: str, content_hash: str, row_count: int
    ) -> DatasetVersionRecord:
        latest = self.session.scalar(
            select(func.max(DatasetVersionRecord.version)).where(
                DatasetVersionRecord.dataset_id == dataset_id
            )
        )
        record = DatasetVersionRecord(
            dataset_id=dataset_id,
            version=(latest or 0) + 1,
            storage_key=storage_key,
            content_hash=content_hash,
            row_count=row_count,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get(self, version_id: UUID) -> DatasetVersionRecord | None:
        return self.session.get(DatasetVersionRecord, version_id)

    def list_for_dataset(self, dataset_id: UUID) -> list[DatasetVersionRecord]:
        statement = (
            select(DatasetVersionRecord)
            .where(DatasetVersionRecord.dataset_id == dataset_id)
            .order_by(DatasetVersionRecord.version)
        )
        return list(self.session.scalars(statement))


class ContractRepository:
    """Store exact contract source text and its caller-computed content hash."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, name: str, content: str, content_hash: str) -> ContractRecord:
        latest = self.session.scalar(
            select(func.max(ContractRecord.version)).where(ContractRecord.name == name)
        )
        record = ContractRecord(
            name=name,
            version=(latest or 0) + 1,
            content=content,
            content_hash=content_hash,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get(self, contract_id: UUID) -> ContractRecord | None:
        return self.session.get(ContractRecord, contract_id)

    def list(self, *, limit: int = 200, offset: int = 0) -> list[ContractRecord]:
        """Return stored contract versions newest-first for the dashboard catalog."""
        statement = select(ContractRecord).order_by(
            ContractRecord.name, ContractRecord.version.desc()
        )
        return list(self.session.scalars(statement.limit(limit).offset(offset)))

    def get_version(self, name: str, version: int) -> ContractRecord | None:
        statement = select(ContractRecord).where(
            ContractRecord.name == name, ContractRecord.version == version
        )
        return self.session.scalar(statement)

    def latest(self, name: str) -> ContractRecord | None:
        statement = (
            select(ContractRecord)
            .where(ContractRecord.name == name)
            .order_by(ContractRecord.version.desc())
            .limit(1)
        )
        return self.session.scalar(statement)


class QualityRunRepository:
    """Persist gate output and eagerly load its child check results for reads."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(
        self,
        dataset_version_id: UUID,
        contract_id: UUID,
        decision: str,
        score: Decimal,
        reasons: Sequence[str],
        check_results: Sequence[CheckResultRecord] = (),
        run_id: UUID | None = None,
    ) -> QualityRunRecord:
        record = QualityRunRecord(
            id=run_id or uuid4(),
            dataset_version_id=dataset_version_id,
            contract_id=contract_id,
            decision=decision,
            score=score,
            reasons=list(reasons),
            check_results=list(check_results),
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get(self, run_id: UUID) -> QualityRunRecord | None:
        statement = (
            select(QualityRunRecord)
            .options(selectinload(QualityRunRecord.check_results))
            .where(QualityRunRecord.id == run_id)
        )
        return self.session.scalar(statement)

    def list(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        dataset_id: UUID | None = None,
    ) -> list[QualityRunRecord]:
        statement = (
            select(QualityRunRecord)
            .options(selectinload(QualityRunRecord.check_results))
            .order_by(QualityRunRecord.created_at.desc(), QualityRunRecord.id)
        )
        if dataset_id is not None:
            statement = statement.join(
                DatasetVersionRecord,
                QualityRunRecord.dataset_version_id == DatasetVersionRecord.id,
            ).where(DatasetVersionRecord.dataset_id == dataset_id)
        return list(self.session.scalars(statement.limit(limit).offset(offset)))


class DriftRunRepository:
    """Persist numeric/categorical drift evidence for a version comparison."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(
        self,
        reference_version_id: UUID,
        current_version_id: UUID,
        drift_detected: bool,
        details: list[dict],
    ) -> DriftRunRecord:
        record = DriftRunRecord(
            reference_version_id=reference_version_id,
            current_version_id=current_version_id,
            drift_detected=drift_detected,
            details=details,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get(self, drift_run_id: UUID) -> DriftRunRecord | None:
        return self.session.get(DriftRunRecord, drift_run_id)
