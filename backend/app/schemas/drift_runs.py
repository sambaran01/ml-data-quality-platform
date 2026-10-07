"""Persisted drift comparison response model."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DriftRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reference_version_id: UUID
    current_version_id: UUID
    drift_detected: bool
    details: list[dict]
    created_at: datetime
