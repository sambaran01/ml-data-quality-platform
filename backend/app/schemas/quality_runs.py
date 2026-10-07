"""Quality-gate request and persisted run response models."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class QualityGateRequest(BaseModel):
    dataset_version_id: UUID
    contract_name: str = Field(min_length=1, max_length=200)
    contract_version: int | None = Field(default=None, ge=1)
    pinned_reference_version_id: UUID | None = None


class CheckResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    check_name: str
    status: str
    severity: str
    expected: Any
    observed: Any
    affected_columns: list[str]
    message: str
    awarded_points: Decimal
    possible_points: Decimal


class QualityRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dataset_version_id: UUID
    contract_id: UUID
    decision: str
    score: Decimal
    reasons: list[str]
    created_at: datetime
    check_results: list[CheckResultRead] = Field(default_factory=list)
