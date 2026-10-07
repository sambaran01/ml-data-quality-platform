"""Validated thresholds for drift comparisons."""

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DriftConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    numeric_bins: int = Field(default=10, ge=1)
    psi_warn: float = Field(default=0.1, ge=0)
    psi_drift: float = Field(default=0.25, ge=0)
    ks_alpha: float = Field(default=0.05, gt=0, lt=1)
    ks_min_effect_size: float = Field(default=0.1, gt=0, le=1)
    jensen_shannon_warn: float = Field(default=0.1, ge=0, le=1)
    jensen_shannon_drift: float = Field(default=0.2, ge=0, le=1)

    @model_validator(mode="after")
    def validate_threshold_order(self) -> "DriftConfig":
        """Ensure configured drift thresholds form increasing effect bands."""
        if self.psi_warn > self.psi_drift:
            raise ValueError("psi_warn must be less than or equal to psi_drift")
        if self.jensen_shannon_warn > self.jensen_shannon_drift:
            raise ValueError(
                "jensen_shannon_warn must be less than or equal to jensen_shannon_drift"
            )
        return self
