"""Contract data models and parsing that do not access the filesystem."""

import hashlib
import re
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


class ColumnContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["integer", "number", "string", "boolean"]
    nullable: bool = True
    minimum: float | None = None
    maximum: float | None = None
    allowed_values: list[str | int | float | bool] | None = None
    regex: str | None = None
    unique: bool = False
    max_missing_pct: float | None = Field(default=None, ge=0, le=100)

    @field_validator("regex")
    @classmethod
    def valid_regex(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                re.compile(value)
            except re.error as error:
                raise ValueError(f"invalid regex: {error}") from error
        return value

    @model_validator(mode="after")
    def ordered_bounds(self) -> "ColumnContract":
        if self.type not in {"integer", "number"} and (
            self.minimum is not None or self.maximum is not None
        ):
            raise ValueError("minimum and maximum require a numeric column type")
        if self.regex is not None and self.type != "string":
            raise ValueError("regex requires a string column type")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("minimum must be less than or equal to maximum")
        if self.allowed_values is not None and not self.allowed_values:
            raise ValueError("allowed_values must not be empty")
        return self


class ContractSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    version: int = Field(ge=1)
    columns: dict[str, ColumnContract] = Field(min_length=1)
    min_rows: int | None = Field(default=None, ge=0)
    max_rows: int | None = Field(default=None, ge=0)
    allow_duplicates: bool = False

    @model_validator(mode="after")
    def ordered_row_bounds(self) -> "ContractSpec":
        if (
            self.min_rows is not None
            and self.max_rows is not None
            and self.min_rows > self.max_rows
        ):
            raise ValueError("min_rows must be less than or equal to max_rows")
        return self


class LoadedContract(BaseModel):
    spec: ContractSpec
    sha256: str


class ContractError(ValueError):
    """Raised when a contract is malformed or violates its schema."""


def parse_contract_yaml(source: str) -> LoadedContract:
    """Validate YAML text and hash its exact bytes for reproducible version tracking."""
    try:
        raw = yaml.safe_load(source)
        spec = ContractSpec.model_validate(raw)
    except yaml.YAMLError as error:
        raise ContractError(f"invalid YAML: {error}") from error
    except ValidationError as error:
        first = error.errors()[0]
        location = ".".join(str(part) for part in first["loc"])
        raise ContractError(f"invalid contract at {location}: {first['msg']}") from error
    except (TypeError, ValueError) as error:
        raise ContractError(f"invalid contract: {error}") from error

    return LoadedContract(spec=spec, sha256=hashlib.sha256(source.encode("utf-8")).hexdigest())
