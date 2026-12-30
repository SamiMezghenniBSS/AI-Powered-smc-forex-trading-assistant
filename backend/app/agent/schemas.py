from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.analysis.multi_timeframe_schemas import (
    MultiTimeframeStatus,
    TimeframeConflict,
    TimeframeRole,
)
from app.analysis.smc_schemas import (
    DetectionStatus,
    FairValueGap,
    OrderBlockCandidate,
    StructureBreak,
    StructureDirection,
    SwingPoint,
)
from app.market_data.models import MarketDataStatus, OhlcCandle, TimeFrame
from app.market_data.symbols import normalize_mt5_symbol
from app.risk.schemas import RiskAssessmentRequest, RiskAssessmentResult, RiskStatus


class AgentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AgentDecision(str, Enum):
    BUY_BIAS = "BUY_BIAS"
    SELL_BIAS = "SELL_BIAS"
    WAIT = "WAIT"
    DATA_UNAVAILABLE = "DATA_UNAVAILABLE"


class AgentStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    POSSIBLE = "POSSIBLE"
    WAITING_CONFIRMATION = "WAITING_CONFIRMATION"
    INVALIDATED = "INVALIDATED"
    DATA_UNAVAILABLE = "DATA_UNAVAILABLE"


class AgentConfidence(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"


class AgentMarketBias(str, Enum):
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    MIXED = "MIXED"
    UNDETERMINED = "UNDETERMINED"


class AgentAnalysisRequest(AgentModel):
    symbol: str = Field(min_length=1, max_length=32)
    as_of: datetime | None = None
    risk_assessment: RiskAssessmentRequest | None = None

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

    @model_validator(mode="after")
    def validate_risk_symbol(self) -> "AgentAnalysisRequest":
        if (
            self.risk_assessment is not None
            and self.risk_assessment.symbol != self.symbol
        ):
            raise ValueError("Risk assessment symbol must match analysis symbol")
        return self


class AgentTimeframeNarrative(AgentModel):
    timeframe: TimeFrame
    explanation: str = Field(min_length=1, max_length=1200)


class AgentScenario(AgentModel):
    direction: StructureDirection
    description: str = Field(min_length=1, max_length=1200)


class AgentNarrative(AgentModel):
    decision: AgentDecision
    confidence: AgentConfidence
    status: AgentStatus
    timeframe_analysis: list[AgentTimeframeNarrative] = Field(
        min_length=1, max_length=4
    )
    scenarios: list[AgentScenario] = Field(default_factory=list, max_length=4)
    invalidation_conditions: list[str] = Field(default_factory=list, max_length=8)
    missing_confirmations: list[str] = Field(default_factory=list, max_length=8)
    beginner_friendly_explanation: str = Field(min_length=1, max_length=3000)

    @model_validator(mode="after")
    def validate_unavailable_status(self) -> "AgentNarrative":
        if (self.decision == AgentDecision.DATA_UNAVAILABLE) != (
            self.status == AgentStatus.DATA_UNAVAILABLE
        ):
            raise ValueError(
                "DATA_UNAVAILABLE decision and status must be used together"
            )
        return self


class AgentMarketDataEvidence(AgentModel):
    timeframe: TimeFrame
    status: MarketDataStatus
    source: str
    closed_candle_count: int = Field(ge=0)
    latest_closed_timestamp: datetime | None
    latest_closed_candle: OhlcCandle | None = None
    reason: str | None = None


class AgentTimeframeAnalysis(AgentModel):
    timeframe: TimeFrame
    role: TimeframeRole
    required: bool
    data_status: MarketDataStatus
    analysis_status: DetectionStatus
    direction: StructureDirection | None
    latest_closed_timestamp: datetime | None
    explanation: str


class AgentSMCEvidence(AgentModel):
    confirmed_bos: list[StructureBreak]
    confirmed_choch: list[StructureBreak]
    relevant_swings: list[SwingPoint]
    active_order_blocks: list[OrderBlockCandidate]
    active_fair_value_gaps: list[FairValueGap]


class AgentAnalysisResponse(AgentModel):
    symbol: str
    decision: AgentDecision
    confidence: AgentConfidence
    confidence_note: str = (
        "Qualitative confidence in the supplied evidence and explanation; "
        "not a probability of success."
    )
    status: AgentStatus
    market_data: list[AgentMarketDataEvidence]
    timeframe_analysis: list[AgentTimeframeAnalysis]
    market_bias: AgentMarketBias
    entry_type: Literal["USER_PROPOSED"] | None = None
    entry_price: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    stop_loss: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    take_profit: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    risk_assessment: RiskAssessmentResult | None
    smc_evidence: AgentSMCEvidence
    confluences: list[str]
    conflicting_signals: list[TimeframeConflict]
    invalidation_conditions: list[str]
    missing_confirmations: list[str]
    possible_scenarios: list[AgentScenario]
    beginner_friendly_explanation: str
    risk_explanation: str

    @model_validator(mode="after")
    def validate_setup_prices(self) -> "AgentAnalysisResponse":
        prices = (self.entry_price, self.stop_loss, self.take_profit)
        if self.entry_type is None and any(price is not None for price in prices):
            raise ValueError("Setup prices require an explicit entry type")
        if self.entry_type is not None:
            if any(price is None for price in prices):
                raise ValueError("A proposed setup must include all validated prices")
            if (
                self.risk_assessment is None
                or self.risk_assessment.status != RiskStatus.VALID
            ):
                raise ValueError("Setup prices require a valid risk assessment")
        if (
            self.risk_assessment is not None
            and self.risk_assessment.symbol != self.symbol
        ):
            raise ValueError("Risk assessment symbol must match response symbol")
        if (
            self.decision == AgentDecision.DATA_UNAVAILABLE
            and self.status != AgentStatus.DATA_UNAVAILABLE
        ):
            raise ValueError("Unavailable data requires DATA_UNAVAILABLE status")
        return self


def market_bias_for(status: MultiTimeframeStatus) -> AgentMarketBias:
    if status == MultiTimeframeStatus.BULLISH_ALIGNMENT:
        return AgentMarketBias.BULLISH
    if status == MultiTimeframeStatus.BEARISH_ALIGNMENT:
        return AgentMarketBias.BEARISH
    if status == MultiTimeframeStatus.MIXED_STRUCTURE:
        return AgentMarketBias.MIXED
    return AgentMarketBias.UNDETERMINED
