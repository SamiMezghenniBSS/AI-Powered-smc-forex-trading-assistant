from datetime import datetime, timezone
from enum import Enum
from math import isfinite
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.market_data.symbols import normalize_mt5_symbol


class TimeFrame(str, Enum):
    M5 = "M5"
    M15 = "M15"
    M30 = "M30"
    H1 = "H1"
    H4 = "H4"
    D1 = "D1"


class MarketDataStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    DATA_UNAVAILABLE = "DATA_UNAVAILABLE"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    DATA_INVALID = "DATA_INVALID"
    DATA_STALE = "DATA_STALE"
    INVALID_REQUEST = "INVALID_REQUEST"


class OhlcCandle(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str = Field(min_length=1)
    timeframe: TimeFrame
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return normalize_mt5_symbol(value)

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @field_validator("open", "high", "low", "close")
    @classmethod
    def validate_finite_price(cls, value: float) -> float:
        if not isfinite(value) or value <= 0:
            raise ValueError("OHLC prices must be finite and greater than zero")
        return value

    @model_validator(mode="after")
    def validate_ohlc_relationships(self) -> "OhlcCandle":
        if self.high < max(self.open, self.close):
            raise ValueError("High must be greater than or equal to open and close")
        if self.low > min(self.open, self.close):
            raise ValueError("Low must be less than or equal to open and close")
        if self.high < self.low:
            raise ValueError("High must be greater than or equal to low")
        return self


class HistoricalDataResponse(BaseModel):
    status: MarketDataStatus
    symbol: str
    timeframe: TimeFrame
    candles: list[OhlcCandle]
    provider: str
    retrieved_at: datetime
    reason: Optional[str] = None
