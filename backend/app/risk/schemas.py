from datetime import datetime, timezone
from enum import Enum
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.market_data.symbols import normalize_mt5_symbol


class RiskStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    RISK_LIMIT_EXCEEDED = "RISK_LIMIT_EXCEEDED"


class CheckStatus(str, Enum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class TradeDirection(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"


class RiskModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AccountRiskInformation(RiskModel):
    balance: float = Field(gt=0, allow_inf_nan=False)
    currency: str = Field(min_length=3, max_length=3)
    captured_at: datetime
    source: str = Field(min_length=1, max_length=128)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        normalized = value.upper()
        if re.fullmatch(r"[A-Z]{3}", normalized) is None:
            raise ValueError("Account currency must be a three-letter currency code")
        return normalized

    @field_validator("captured_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return require_aware_utc(value, "Account capture time")


class BrokerSymbolSpecifications(RiskModel):
    contract_size: float = Field(gt=0, allow_inf_nan=False)
    tick_size: float = Field(gt=0, allow_inf_nan=False)
    tick_value_per_lot: float = Field(gt=0, allow_inf_nan=False)
    tick_value_currency: str = Field(min_length=3, max_length=3)
    volume_step: float = Field(gt=0, allow_inf_nan=False)
    minimum_volume: float = Field(gt=0, allow_inf_nan=False)
    maximum_volume: float = Field(gt=0, allow_inf_nan=False)
    captured_at: datetime
    source: str = Field(min_length=1, max_length=128)

    @field_validator("tick_value_currency")
    @classmethod
    def normalize_tick_currency(cls, value: str) -> str:
        normalized = value.upper()
        if re.fullmatch(r"[A-Z]{3}", normalized) is None:
            raise ValueError("Tick value currency must be a three-letter currency code")
        return normalized

    @field_validator("captured_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return require_aware_utc(value, "Symbol specification capture time")

    @model_validator(mode="after")
    def validate_volume_bounds(self) -> "BrokerSymbolSpecifications":
        if self.minimum_volume > self.maximum_volume:
            raise ValueError("Minimum volume cannot exceed maximum volume")
        return self


class RiskAssessmentRequest(RiskModel):
    symbol: str = Field(min_length=1, max_length=32)
    direction: TradeDirection
    entry: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    risk_percent: float | None = None
    daily_risk_used_percent: float | None = None
    current_theoretical_positions: int | None = Field(
        default=None, ge=0, le=1_000_000
    )
    account: AccountRiskInformation | None = None
    symbol_specifications: BrokerSymbolSpecifications | None = None
    as_of: datetime | None = None

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return normalize_mt5_symbol(value)

    @field_validator("as_of")
    @classmethod
    def normalize_as_of(cls, value: datetime | None) -> datetime | None:
        return None if value is None else require_aware_utc(value, "Analysis time")


class RiskCheck(RiskModel):
    name: str
    status: CheckStatus
    reason: str
    actual_value: float | None = None
    limit_value: float | None = None


class RiskAssessmentResult(RiskModel):
    status: RiskStatus
    symbol: str
    direction: TradeDirection
    as_of: datetime
    stop_loss_distance: float | None = None
    potential_reward: float | None = None
    risk_reward_ratio: float | None = None
    risk_percent: float | None = None
    theoretical_risk_budget: float | None = None
    theoretical_position_size: float | None = None
    theoretical_position_units: float | None = None
    theoretical_monetary_risk: float | None = None
    monetary_risk_currency: str | None = None
    position_size_unit: str | None = None
    position_size_unavailable_reason: str | None = None
    checks: list[RiskCheck]
    rejection_reasons: list[str]
    disclaimer: str = (
        "Simulation guardrails only; values are not a guarantee of safety or "
        "a recommendation to trade. No broker operation was performed."
    )


def require_aware_utc(value: datetime, name: str) -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{name} must include a timezone")
    return value.astimezone(timezone.utc)
