"""Validate incident transitions and preserve their audit history."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import IncidentEventRecord, IncidentRecord

ALLOWED_TRANSITIONS = {
    "OPEN": {"ACKNOWLEDGED", "RESOLVED", "IGNORED"},
    "ACKNOWLEDGED": {"RESOLVED", "IGNORED"},
    "RESOLVED": set(),
    "IGNORED": set(),
}


class InvalidIncidentTransition(ValueError):
    """Raised when a requested incident lifecycle change is not allowed."""


def list_incidents(session: Session, *, limit: int = 100, offset: int = 0) -> list[IncidentRecord]:
    """List incidents newest first, with their audit events loaded for responses."""
    statement = (
        select(IncidentRecord)
        .options(selectinload(IncidentRecord.events))
        .order_by(IncidentRecord.created_at.desc(), IncidentRecord.id)
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(statement))


def get_incident(session: Session, incident_id: UUID) -> IncidentRecord | None:
    """Load one incident and its chronological lifecycle history."""
    statement = (
        select(IncidentRecord)
        .options(selectinload(IncidentRecord.events))
        .where(IncidentRecord.id == incident_id)
    )
    return session.scalar(statement)


def transition_incident(
    session: Session,
    incident_id: UUID,
    to_status: str,
    *,
    actor: str,
    reason: str | None = None,
) -> IncidentRecord:
    """Lock, validate, update, and audit one lifecycle transition atomically."""
    incident = session.scalar(
        select(IncidentRecord).where(IncidentRecord.id == incident_id).with_for_update()
    )
    if incident is None:
        raise LookupError(f"incident {incident_id} was not found")
    if to_status not in ALLOWED_TRANSITIONS.get(incident.status, set()):
        raise InvalidIncidentTransition(
            f"cannot transition incident from {incident.status} to {to_status}"
        )

    previous = incident.status
    incident.status = to_status
    incident.updated_at = datetime.now(UTC)
    if to_status in {"RESOLVED", "IGNORED"}:
        incident.active_dedup_key = None
    incident.events.append(
        IncidentEventRecord(
            event_type="STATUS_CHANGED",
            from_status=previous,
            to_status=to_status,
            actor=actor,
            reason=reason,
        )
    )
    session.flush()
    return incident
