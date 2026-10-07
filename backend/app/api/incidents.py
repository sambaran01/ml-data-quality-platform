"""Incident listing, lookup, and lifecycle transition endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db_session
from app.auth import require_roles
from app.incidents.lifecycle import (
    InvalidIncidentTransition,
    get_incident,
    list_incidents,
    transition_incident,
)
from app.schemas.incidents import IncidentRead, IncidentTransitionRequest

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("", response_model=list[IncidentRead])
def get_incidents(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db_session),
) -> list:
    """List recent incidents with lifecycle events."""
    return list_incidents(session, limit=limit, offset=offset)


@router.get("/{incident_id}", response_model=IncidentRead)
def get_incident_by_id(
    incident_id: UUID, session: Session = Depends(get_db_session)
) -> IncidentRead:
    """Return one incident and its complete status-change history."""
    incident = get_incident(session, incident_id)
    if incident is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found")
    return incident


@router.post("/{incident_id}/transitions", response_model=IncidentRead)
def change_incident_status(
    incident_id: UUID,
    payload: IncidentTransitionRequest,
    session: Session = Depends(get_db_session),
    _user=Depends(require_roles("Admin", "Engineer")),
) -> IncidentRead:
    """Apply one valid lifecycle transition and append its audit event."""
    try:
        with session.begin():
            incident = transition_incident(
                session,
                incident_id,
                payload.to_status,
                actor=payload.actor,
                reason=payload.reason,
            )
            incident_id = incident.id
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found") from exc
    except InvalidIncidentTransition as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return get_incident(session, incident_id)
