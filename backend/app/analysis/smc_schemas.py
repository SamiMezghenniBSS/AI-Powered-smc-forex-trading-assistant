from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.market_data.models import TimeFrame


class SMCModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("SMC timestamps must be timezone-aware")
    return value.astimezone(timezone.utc)


def normalize_optional_utc(value: datetime | None) -> datetime | None:
    return None if value is None else normalize_utc(value)


class DetectionStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    NONE = "NONE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    UNCONFIRMED = "UNCONFIRMED"


class SwingType(str, Enum):
    HIGH = "HIGH"
    LOW = "LOW"


class StructureDirection(str, Enum):
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    NEUTRAL = "NEUTRAL"


class BreakType(str, Enum):
    BOS = "BOS"
    CHOCH = "CHOCH"


class ZoneBoundary(str, Enum):
    FULL_RANGE = "FULL_RANGE"
    BODY = "BODY"


class OrderBlockStatus(str, Enum):
    ACTIVE = "ACTIVE"
    MITIGATED = "MITIGATED"
    INVALIDATED = "INVALIDATED"


class GapStatus(str, Enum):
    ACTIVE = "ACTIVE"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FULLY_FILLED = "FULLY_FILLED"
    INVALIDATED = "INVALIDATED"


class SwingConfig(SMCModel):
    left_bars: int = Field(default=2, ge=1, le=20)
    right_bars: int = Field(default=2, ge=1, le=20)


class OrderBlockConfig(SMCModel):
    search_window: int = Field(default=5, ge=1, le=100)
    zone_boundary: ZoneBoundary = ZoneBoundary.FULL_RANGE


class SMCConfig(SMCModel):
    swings: SwingConfig = Field(default_factory=SwingConfig)
    order_blocks: OrderBlockConfig = Field(default_factory=OrderBlockConfig)
    stale_after_seconds: int = Field(default=300, ge=0)


class SwingPoint(SMCModel):
    id: str
    symbol: str
    timeframe: TimeFrame
    type: SwingType
    price: float = Field(gt=0, allow_inf_nan=False)
    timestamp: datetime
    confirmation_timestamp: datetime
    source: str = Field(min_length=1, max_length=128)
    left_bars: int = Field(ge=1)
    right_bars: int = Field(ge=1)
    evidence: str = Field(min_length=1)

    @field_validator("timestamp", "confirmation_timestamp")
    @classmethod
    def normalize_timestamps(cls, value: datetime) -> datetime:
        return normalize_utc(value)

    @model_validator(mode="after")
    def validate_confirmation(self) -> "SwingPoint":
        if self.confirmation_timestamp <= self.timestamp:
            raise ValueError("Swing confirmation must occur after the pivot candle")
        return self


class SwingDetection(SMCModel):
    status: DetectionStatus
    symbol: str
    timeframe: TimeFrame
    source: str = Field(min_length=1, max_length=128)
    as_of: datetime
    config: SwingConfig
    swings: list[SwingPoint]
    reason: str | None = None

    _normalize_as_of = field_validator("as_of")(normalize_utc)


class StructureBreak(SMCModel):
    id: str
    symbol: str
    timeframe: TimeFrame
    type: BreakType
    direction: StructureDirection
    previous_direction: StructureDirection
    reference_swing: SwingPoint
    candle_timestamp: datetime
    confirmation_timestamp: datetime
    close: float = Field(gt=0, allow_inf_nan=False)
    source: str = Field(min_length=1, max_length=128)
    evidence: str = Field(min_length=1)

    _normalize_timestamps = field_validator(
        "candle_timestamp", "confirmation_timestamp"
    )(normalize_utc)

    @model_validator(mode="after")
    def validate_direction(self) -> "StructureBreak":
        if (
            self.direction == StructureDirection.NEUTRAL
            or self.previous_direction == StructureDirection.NEUTRAL
        ):
            raise ValueError("A structural break requires a directional context")
        expected_swing = (
            SwingType.HIGH
            if self.direction == StructureDirection.BULLISH
            else SwingType.LOW
        )
        if self.reference_swing.type != expected_swing:
            raise ValueError("Break direction does not match the reference swing type")
        if self.reference_swing.confirmation_timestamp > self.candle_timestamp:
            raise ValueError("Break reference must be confirmed before its candle opens")
        if (
            self.reference_swing.symbol != self.symbol
            or self.reference_swing.timeframe != self.timeframe
            or self.reference_swing.source != self.source
        ):
            raise ValueError("Break reference identity and source must match the event")
        if (
            self.direction == StructureDirection.BULLISH
            and self.close <= self.reference_swing.price
        ):
            raise ValueError("Bullish break close must be strictly above its level")
        if (
            self.direction == StructureDirection.BEARISH
            and self.close >= self.reference_swing.price
        ):
            raise ValueError("Bearish break close must be strictly below its level")
        if self.direction == self.previous_direction:
            if self.type != BreakType.BOS:
                raise ValueError("CHOCH direction must oppose prior direction")
        elif self.type != BreakType.CHOCH:
            raise ValueError("BOS direction must match prior direction")
        if self.confirmation_timestamp <= self.candle_timestamp:
            raise ValueError("Break confirmation must follow its candle open")
        return self


class StructureBreakDetection(SMCModel):
    status: DetectionStatus
    symbol: str
    timeframe: TimeFrame
    source: str = Field(min_length=1, max_length=128)
    as_of: datetime
    initial_direction: StructureDirection | None = None
    events: list[StructureBreak]
    reason: str | None = None

    _normalize_as_of = field_validator("as_of")(normalize_utc)


class OrderBlockCandidate(SMCModel):
    id: str
    symbol: str
    timeframe: TimeFrame
    direction: StructureDirection
    lower_bound: float = Field(gt=0, allow_inf_nan=False)
    upper_bound: float = Field(gt=0, allow_inf_nan=False)
    candidate_timestamp: datetime
    created_at: datetime
    status: OrderBlockStatus
    status_timestamp: datetime | None = None
    linked_break_id: str
    source: str = Field(min_length=1, max_length=128)
    zone_boundary: ZoneBoundary
    evidence: str = Field(min_length=1)

    _normalize_timestamps = field_validator(
        "candidate_timestamp", "created_at", "status_timestamp"
    )(normalize_optional_utc)

    @model_validator(mode="after")
    def validate_zone(self) -> "OrderBlockCandidate":
        if self.lower_bound >= self.upper_bound:
            raise ValueError("Order-block lower bound must be below upper bound")
        if self.direction == StructureDirection.NEUTRAL:
            raise ValueError("Order-block candidates require a direction")
        return self


class OrderBlockDetection(SMCModel):
    status: DetectionStatus
    symbol: str
    timeframe: TimeFrame
    source: str = Field(min_length=1, max_length=128)
    as_of: datetime
    config: OrderBlockConfig
    candidates: list[OrderBlockCandidate]
    reason: str | None = None

    _normalize_as_of = field_validator("as_of")(normalize_utc)


class FairValueGap(SMCModel):
    id: str
    symbol: str
    timeframe: TimeFrame
    direction: StructureDirection
    lower_bound: float = Field(gt=0, allow_inf_nan=False)
    upper_bound: float = Field(gt=0, allow_inf_nan=False)
    first_candle_timestamp: datetime
    middle_candle_timestamp: datetime
    third_candle_timestamp: datetime
    created_at: datetime
    status: GapStatus
    status_timestamp: datetime | None = None
    source: str = Field(min_length=1, max_length=128)
    evidence: str = Field(min_length=1)

    _normalize_timestamps = field_validator(
        "first_candle_timestamp",
        "middle_candle_timestamp",
        "third_candle_timestamp",
        "created_at",
        "status_timestamp",
    )(normalize_optional_utc)

    @model_validator(mode="after")
    def validate_zone_and_order(self) -> "FairValueGap":
        if self.lower_bound >= self.upper_bound:
            raise ValueError("Fair Value Gap lower bound must be below upper bound")
        if self.direction == StructureDirection.NEUTRAL:
            raise ValueError("Fair Value Gaps require a direction")
        if not (
            self.first_candle_timestamp
            < self.middle_candle_timestamp
            < self.third_candle_timestamp
            < self.created_at
        ):
            raise ValueError("Fair Value Gap candle timestamps must be chronological")
        return self


class FairValueGapDetection(SMCModel):
    status: DetectionStatus
    symbol: str
    timeframe: TimeFrame
    source: str = Field(min_length=1, max_length=128)
    as_of: datetime
    gaps: list[FairValueGap]
    reason: str | None = None

    _normalize_as_of = field_validator("as_of")(normalize_utc)


class SMCAnalysisResult(SMCModel):
    status: DetectionStatus
    symbol: str
    timeframe: TimeFrame
    source: str = Field(min_length=1, max_length=128)
    as_of: datetime
    swings: SwingDetection
    structure_breaks: StructureBreakDetection
    order_blocks: OrderBlockDetection
    fair_value_gaps: FairValueGapDetection
    reason: str | None = None

    _normalize_as_of = field_validator("as_of")(normalize_utc)
