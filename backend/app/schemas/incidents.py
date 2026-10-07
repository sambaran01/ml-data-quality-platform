"""HTTP request and response models for incident lifecycle operations."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class IncidentTransitionRequest(BaseModel):
    to_status: Literal["ACKNOWLEDGED", "RESOLVED", "IGNORED"]
    actor: str = Field(default="api", min_length=1, max_length=200)
    reason: str | None = Field(default=None, max_length=4000)


class IncidentEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str
    from_status: str | None
    to_status: str | None
    actor: str
    reason: str | None
    created_at: datetime


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dataset_id: UUID
    contract_id: UUID
    first_quality_run_id: UUID
    latest_quality_run_id: UUID
    check_name: str
    title: str
    description: str
    severity: str
    status: str
    occurrence_count: int
    created_at: datetime
    updated_at: datetime
    events: list[IncidentEventRead] = Field(default_factory=list)
