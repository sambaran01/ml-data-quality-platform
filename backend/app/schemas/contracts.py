"""Contract API response models."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.quality.contracts import ContractSpec


class ContractRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    version: int
    content: str
    content_hash: str
    created_at: datetime
    spec: ContractSpec
