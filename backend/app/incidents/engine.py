"""Create one active incident per dataset, contract, and failing check."""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import DatasetVersionRecord, IncidentRecord, QualityRunRecord


class IncidentEngine:
    """Convert persisted failed checks into deduplicated incident records."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_for_quality_run(self, run: QualityRunRecord) -> list[IncidentRecord]:
        """Create or refresh incidents for failed checks in a committed run."""
        created: list[IncidentRecord] = []
        version = self.session.get(DatasetVersionRecord, run.dataset_version_id)
        if version is None:
            raise LookupError(f"dataset version for quality run {run.id} was not found")
        for check in run.check_results:
            if check.status != "FAIL":
                continue
            dedup_key = f"{version.dataset_id}:{run.contract_id}:{check.check_name}"
            statement = (
                insert(IncidentRecord)
                .values(
                    dataset_id=version.dataset_id,
                    contract_id=run.contract_id,
                    first_quality_run_id=run.id,
                    latest_quality_run_id=run.id,
                    check_name=check.check_name,
                    title=f"{check.check_name} check failed",
                    description=check.message,
                    severity=check.severity,
                    status="OPEN",
                    occurrence_count=1,
                    active_dedup_key=dedup_key,
                )
                .on_conflict_do_update(
                    constraint="uq_incidents_active_dedup_key",
                    set_={
                        "latest_quality_run_id": run.id,
                        "description": check.message,
                        "severity": check.severity,
                        "occurrence_count": IncidentRecord.occurrence_count + 1,
                    },
                )
                .returning(IncidentRecord)
                .execution_options(populate_existing=True)
            )
            incident = self.session.scalars(statement).one()
            created.append(incident)
        return created
