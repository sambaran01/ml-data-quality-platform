"""Persisted quality-run reads and the pipeline quality gate endpoint."""

import logging
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pandas.errors import EmptyDataError, ParserError
from sqlalchemy.orm import Session

from app.adapters.storage import ObjectStorage
from app.api.dependencies import get_db_session, get_object_storage
from app.auth import require_roles
from app.drift.reference import select_reference_version
from app.events.queue import PostgresOutboxQueue
from app.metrics import QUALITY_FAILURES, QUALITY_RUNS
from app.models import QualityRunRecord
from app.quality.scoring import GateResult
from app.repositories.records import (
    ContractRepository,
    DatasetVersionRepository,
    DriftRunRepository,
    QualityRunRepository,
)
from app.schemas.quality_runs import QualityGateRequest, QualityRunRead
from app.services.quality_gate import (
    evaluate_stored_dataset,
    load_drift_config,
    load_quality_config,
    persistable_check_results,
)

router = APIRouter(tags=["quality runs"])
logger = logging.getLogger(__name__)


@router.post("/pipeline/quality-gate", response_model=GateResult)
def run_quality_gate(
    payload: QualityGateRequest,
    session: Session = Depends(get_db_session),
    storage: ObjectStorage = Depends(get_object_storage),
    _user=Depends(require_roles("Admin", "Engineer")),
) -> GateResult:
    """Score a stored dataset version and atomically persist its full evidence."""
    try:
        with session.begin():
            dataset_version = DatasetVersionRepository(session).get(payload.dataset_version_id)
            if dataset_version is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset version not found")
            contracts = ContractRepository(session)
            contract = (
                contracts.get_version(payload.contract_name, payload.contract_version)
                if payload.contract_version is not None
                else contracts.latest(payload.contract_name)
            )
            if contract is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Contract not found")
            try:
                reference_version = select_reference_version(
                    session,
                    dataset_version.id,
                    payload.pinned_reference_version_id,
                )
            except LookupError as exc:
                raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
            try:
                config = load_quality_config()
                drift_config = load_drift_config()
                gate, results, drift_assessment = evaluate_stored_dataset(
                    storage,
                    dataset_version.storage_key,
                    contract.content,
                    config,
                    drift_config,
                    reference_version.storage_key if reference_version else None,
                )
            except FileNotFoundError as exc:
                raise HTTPException(
                    status.HTTP_500_INTERNAL_SERVER_ERROR, "Stored dataset object is missing"
                ) from exc
            except (EmptyDataError, ParserError, UnicodeDecodeError, ValueError) as exc:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT, "Stored dataset CSV is invalid"
                ) from exc

            record = QualityRunRepository(session).add(
                dataset_version_id=dataset_version.id,
                contract_id=contract.id,
                decision=gate.decision,
                score=Decimal(str(gate.score)),
                reasons=gate.reasons,
                check_results=persistable_check_results(results, config),
                run_id=UUID(gate.run_id),
            )
            if record.decision == "BLOCK":
                PostgresOutboxQueue(session).enqueue(
                    "quality_run.failed",
                    {"quality_run_id": str(record.id)},
                    f"quality-run:{record.id}:failed",
                )
            if reference_version is not None and drift_assessment is not None:
                DriftRunRepository(session).add(
                    reference_version_id=reference_version.id,
                    current_version_id=dataset_version.id,
                    drift_detected=drift_assessment.drift_detected,
                    details=drift_assessment.details,
                )
            response = gate.model_copy(update={"run_id": str(record.id)})
    except HTTPException:
        raise
    QUALITY_RUNS.labels(response.decision).inc()
    if response.decision == "BLOCK":
        QUALITY_FAILURES.inc()
    logger.info(
        "quality gate completed",
        extra={"run_id": response.run_id, "decision": response.decision},
    )
    return response


@router.get("/quality-runs", response_model=list[QualityRunRead])
def list_quality_runs(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    dataset_id: UUID | None = Query(default=None),
    session: Session = Depends(get_db_session),
) -> list[QualityRunRecord]:
    """Return persisted quality runs with their individual check evidence."""
    return QualityRunRepository(session).list(limit=limit, offset=offset, dataset_id=dataset_id)


@router.get("/quality-runs/{run_id}", response_model=QualityRunRead)
def get_quality_run(run_id: UUID, session: Session = Depends(get_db_session)) -> QualityRunRecord:
    """Fetch one persisted result by the run ID returned from the gate."""
    run = QualityRunRepository(session).get(run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Quality run not found")
    return run
