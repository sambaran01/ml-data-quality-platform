"""Dataset API models."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class DatasetVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: int
    content_hash: str
    row_count: int
    created_at: datetime


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    created_at: datetime
    versions: list[DatasetVersionRead] = Field(default_factory=list)


class DistributionBin(BaseModel):
    label: str
    lower: float | None = None
    upper: float | None = None
    reference_count: int
    current_count: int


class DistributionComparison(BaseModel):
    column: str
    kind: str
    reference_version_id: UUID | None
    current_version_id: UUID
    reference_sample_count: int
    current_sample_count: int
    truncated: bool
    bins: list[DistributionBin]
