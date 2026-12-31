from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.market_data.symbols import normalize_mt5_symbol
from app.analysis.smc_schemas import (
    DetectionStatus,
    FairValueGap,
    OrderBlockCandidate,
    SMCAnalysisResult,
    StructureBreak,
    StructureDirection,
    SwingPoint,
)
from app.market_data.models import MarketDataStatus, OhlcCandle, TimeFrame
from app.core.multi_timeframe_config import MultiTimeframeConfig


class MultiTimeframeStatus(str, Enum):
    BULLISH_ALIGNMENT = "BULLISH_ALIGNMENT"
    BEARISH_ALIGNMENT = "BEARISH_ALIGNMENT"
    MIXED_STRUCTURE = "MIXED_STRUCTURE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class TimeframeRole(str, Enum):
    HIGHER = "HIGHER"
    INTERMEDIATE = "INTERMEDIATE"
    AREAS = "AREAS"
    CONFIRMATION = "CONFIRMATION"


class ZoneType(str, Enum):
    SWING_LEVEL = "SWING_LEVEL"
    ORDER_BLOCK = "ORDER_BLOCK"
    FAIR_VALUE_GAP = "FAIR_VALUE_GAP"


class MultiTimeframeModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AnalysisParameters(MultiTimeframeModel):
    history_candles: int | None = Field(default=None, ge=20, le=5000)
    minimum_candles: int | None = Field(default=None, ge=4, le=5000)


class MultiTimeframeRequest(MultiTimeframeModel):
    symbol: str = Field(min_length=1, max_length=32)
    as_of: datetime | None = None
    timeframe_config: MultiTimeframeConfig | None = None
    analysis_parameters: AnalysisParameters | None = None

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return normalize_mt5_symbol(value)

    @field_validator("as_of")
    @classmethod
    def normalize_as_of(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("as_of must include a timezone")
        return value.astimezone(timezone.utc)

    def resolve_config(self, default: MultiTimeframeConfig) -> MultiTimeframeConfig:
        values = (self.timeframe_config or default).model_dump()
        if self.analysis_parameters is not None:
            overrides = self.analysis_parameters.model_dump(exclude_unset=True)
            values.update(
                {key: value for key, value in overrides.items() if value is not None}
            )
        return MultiTimeframeConfig.model_validate(values)


class TimeframeConflict(MultiTimeframeModel):
    timeframe: TimeFrame
    role: TimeframeRole
    higher_timeframe_direction: StructureDirection
    timeframe_direction: StructureDirection
    as_of: datetime
    evidence: str


class PotentialZone(MultiTimeframeModel):
    id: str
    type: ZoneType
    role: str
    timeframe: TimeFrame
    lower_bound: float = Field(gt=0, allow_inf_nan=False)
    upper_bound: float = Field(gt=0, allow_inf_nan=False)
    timestamp: datetime
    source: str
    evidence: str


class TimeframeAnalysis(MultiTimeframeModel):
    timeframe: TimeFrame
    role: TimeframeRole
    required: bool
    data_status: MarketDataStatus
    analysis_status: DetectionStatus
    source: str
    candle_count: int = Field(ge=0)
    latest_closed_timestamp: datetime | None = None
    latest_closed_candle: OhlcCandle | None = None
    direction: StructureDirection | None = None
    smc: SMCAnalysisResult | None = None
    reason: str | None = None


class MultiTimeframeOverview(MultiTimeframeModel):
    symbol: str
    as_of: datetime
    status: MultiTimeframeStatus
    higher_timeframe: TimeFrame
    higher_timeframe_direction: StructureDirection | None = None
    latest_bos: list[StructureBreak]
    latest_choch: list[StructureBreak]
    relevant_swing_levels: list[SwingPoint]
    active_order_blocks: list[OrderBlockCandidate]
    active_fair_value_gaps: list[FairValueGap]
    potential_support: list[PotentialZone]
    potential_resistance: list[PotentialZone]
    conflicts: list[TimeframeConflict]
    evidence: list[str]
    reason: str | None = None


class MultiTimeframeAnalysis(MultiTimeframeModel):
    symbol: str
    as_of: datetime
    status: MultiTimeframeStatus
    timeframes: list[TimeframeAnalysis]
    overview: MultiTimeframeOverview
