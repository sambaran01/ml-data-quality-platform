"""Typed configuration for quality checks and gate scoring."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class QualityConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    check_weights: dict[str, float]
    critical_thresholds: dict[str, int]
    warning_credit: float = Field(ge=0, le=1, default=0.5)
    pass_minimum: float = Field(ge=0, le=100, default=98)
    block_below: float = Field(ge=0, le=100, default=60)
    critical_missing_pct: float = Field(ge=0, le=100, default=20)
    categorical_warn_pct: float = Field(ge=0, le=100, default=0)

    @field_validator("check_weights")
    @classmethod
    def weights_sum_to_100(cls, value: dict[str, float]) -> dict[str, float]:
        if any(weight < 0 for weight in value.values()):
            raise ValueError("check weights must be non-negative")
        if round(sum(value.values()), 6) != 100:
            raise ValueError("check weights must sum to 100")
        return value

    @field_validator("critical_thresholds")
    @classmethod
    def thresholds_are_positive(cls, value: dict[str, int]) -> dict[str, int]:
        if any(threshold < 1 for threshold in value.values()):
            raise ValueError("critical thresholds must be positive integers")
        required = {"schema", "type", "range", "duplicates", "uniqueness", "row_count"}
        missing = sorted(required - value.keys())
        if missing:
            raise ValueError(f"missing critical thresholds for: {missing}")
        return value

    def is_critical(self, check_name: str, issue_count: int) -> bool:
        """Apply the configured issue-count cutoff for a check's critical severity."""
        return issue_count >= self.critical_thresholds[check_name]
