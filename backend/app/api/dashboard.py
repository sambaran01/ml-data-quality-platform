"""Read-only aggregates used by the dashboard landing page."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import get_db_session
from app.models import (
    DatasetRecord,
    DatasetVersionRecord,
    IncidentRecord,
    QualityRunRecord,
)
from app.schemas.quality_runs import QualityRunRead
from app.services.quality_gate import load_drift_config, load_quality_config

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/config")
def dashboard_config() -> dict[str, float]:
    """Expose the score boundaries currently used by the quality gate."""
    config = load_quality_config()
    return {"pass_minimum": config.pass_minimum, "block_below": config.block_below}


@router.get("/drift-config")
def dashboard_drift_config() -> dict[str, float]:
    """Expose configured drift effect thresholds for the dashboard charts."""
    config = load_drift_config()
    return {"psi_warn": config.psi_warn, "psi_drift": config.psi_drift}


@router.get("/summary")
def dashboard_summary(session: Session = Depends(get_db_session)) -> dict:
    """Summarize current persisted activity without triggering any quality work."""
    recent_statement = (
        select(QualityRunRecord)
        .options(selectinload(QualityRunRecord.check_results))
        .order_by(QualityRunRecord.created_at.desc(), QualityRunRecord.id)
        .limit(8)
    )
    recent_runs = session.scalars(recent_statement).all()
    return {
        "dataset_count": session.scalar(select(func.count()).select_from(DatasetRecord)) or 0,
        "quality_run_count": session.scalar(select(func.count()).select_from(QualityRunRecord))
        or 0,
        "open_incident_count": session.scalar(
            select(func.count())
            .select_from(IncidentRecord)
            .where(IncidentRecord.status.in_(["OPEN", "ACKNOWLEDGED"]))
        )
        or 0,
        "blocked_run_count": session.scalar(
            select(func.count())
            .select_from(QualityRunRecord)
            .where(QualityRunRecord.decision == "BLOCK")
        )
        or 0,
        "recent_runs": [
            QualityRunRead.model_validate(run).model_dump(mode="json") for run in recent_runs
        ],
    }


@router.get("/score-trend")
def score_trend(
    dataset_id: UUID | None = Query(default=None),
    limit: int = Query(default=40, ge=1, le=200),
    session: Session = Depends(get_db_session),
) -> list[dict]:
    """Return chronological persisted scores, optionally narrowed to one dataset."""
    statement = (
        select(QualityRunRecord, DatasetVersionRecord, DatasetRecord)
        .join(DatasetVersionRecord, QualityRunRecord.dataset_version_id == DatasetVersionRecord.id)
        .join(DatasetRecord, DatasetVersionRecord.dataset_id == DatasetRecord.id)
        .order_by(QualityRunRecord.created_at.desc(), QualityRunRecord.id)
        .limit(limit)
    )
    if dataset_id is not None:
        statement = statement.where(DatasetRecord.id == dataset_id)
    rows = list(session.execute(statement))
    rows.reverse()
    return [
        {
            "run_id": str(run.id),
            "dataset_id": str(dataset.id),
            "dataset_name": dataset.name,
            "version": version.version,
            "score": float(run.score),
            "decision": run.decision,
            "created_at": run.created_at.isoformat(),
        }
        for run, version, dataset in rows
    ]
