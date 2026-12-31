from datetime import datetime, timezone
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class BrokerRiskInputs(BaseModel):
    """Private read-only account and instrument inputs for risk validation."""

    model_config = ConfigDict(extra="forbid")

    balance: float = Field(gt=0, allow_inf_nan=False)
    account_currency: str = Field(min_length=3, max_length=3)
    contract_size: float = Field(gt=0, allow_inf_nan=False)
    tick_size: float = Field(gt=0, allow_inf_nan=False)
    tick_value_per_lot: float = Field(gt=0, allow_inf_nan=False)
    volume_step: float = Field(gt=0, allow_inf_nan=False)
    minimum_volume: float = Field(gt=0, allow_inf_nan=False)
    maximum_volume: float = Field(gt=0, allow_inf_nan=False)
    captured_at: datetime
    source: str = Field(min_length=1, max_length=128)

    @field_validator("account_currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        normalized = value.upper()
        if re.fullmatch(r"[A-Z]{3}", normalized) is None:
            raise ValueError("Account currency must be a three-letter code")
        return normalized

    @field_validator("captured_at")
    @classmethod
    def normalize_captured_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Risk input capture time must include a timezone")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_volume_bounds(self) -> "BrokerRiskInputs":
        if self.minimum_volume > self.maximum_volume:
            raise ValueError("Minimum volume cannot exceed maximum volume")
        return self
