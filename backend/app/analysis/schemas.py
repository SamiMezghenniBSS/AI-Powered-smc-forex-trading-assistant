from datetime import datetime, timezone
from enum import Enum
import re

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.analysis.smc_schemas import SMCAnalysisResult
from app.market_data.models import HistoricalDataResponse, TimeFrame
from app.market_data.symbols import normalize_mt5_symbol


class AnalysisStatus(str, Enum):
    COMPLETE = "COMPLETE"
    INCOMPLETE = "INCOMPLETE"


class PairAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    start: datetime
    end: datetime
    timeframes: list[TimeFrame] = Field(
        default_factory=lambda: [
            TimeFrame.H4,
            TimeFrame.H1,
            TimeFrame.M15,
            TimeFrame.M5,
        ],
        min_length=1,
    )
    limit: int | None = Field(default=None, ge=1, le=5000)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        try:
            normalized = normalize_mt5_symbol(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        if re.fullmatch(r"[A-Z]{6}[A-Za-z0-9._-]{0,26}", normalized) is None:
            raise ValueError("Symbol must be a six-letter Forex pair, optionally broker-suffixed")
        return normalized

    @field_validator("start", "end")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @field_validator("timeframes")
    @classmethod
    def require_unique_timeframes(
        cls,
        values: list[TimeFrame],
    ) -> list[TimeFrame]:
        if len(values) != len(set(values)):
            raise ValueError("Timeframes must be unique")
        return values

    @model_validator(mode="after")
    def validate_time_range(self) -> "PairAnalysisRequest":
        if self.start >= self.end:
            raise ValueError("start must be before end")
        return self


class PairAnalysisResponse(BaseModel):
    symbol: str
    status: AnalysisStatus
    requested_at: datetime
    timeframes: list[HistoricalDataResponse]
    smc_analysis: list[SMCAnalysisResult] = Field(default_factory=list)


class ScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit_per_timeframe: int = Field(default=200, ge=1, le=5000)


class ScanResponse(BaseModel):
    status: AnalysisStatus
    scanned_at: datetime
    results: list[PairAnalysisResponse]
