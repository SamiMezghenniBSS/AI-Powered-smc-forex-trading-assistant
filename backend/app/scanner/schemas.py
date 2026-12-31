from datetime import datetime, timezone
from enum import Enum
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.analysis.multi_timeframe_schemas import (
    AnalysisParameters,
    MultiTimeframeAnalysis,
)
from app.analysis.schemas import AnalysisStatus
from app.core.multi_timeframe_config import MultiTimeframeConfig
from app.market_data.symbols import normalize_mt5_symbol
from app.risk.schemas import RiskAssessmentResult, RiskStatus, TradeDirection


class ScannerModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SetupStatus(str, Enum):
    DETECTED = "DETECTED"
    WAITING_CONFIRMATION = "WAITING_CONFIRMATION"
    CONFIRMED = "CONFIRMED"
    INVALIDATED = "INVALIDATED"
    EXPIRED = "EXPIRED"
    REJECTED = "REJECTED"


class WatchlistEntry(ScannerModel):
    symbol: str
    broker_symbol: str
    enabled: bool = True

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, value: str) -> str:
        normalized = normalize_mt5_symbol(value)
        if re.fullmatch(r"[A-Z]{6}", normalized) is None:
            raise ValueError("Watchlist symbol must be a six-letter Forex pair")
        return normalized

    @field_validator("broker_symbol")
    @classmethod
    def normalize_broker_symbol(cls, value: str) -> str:
        return normalize_mt5_symbol(value)

    @model_validator(mode="after")
    def validate_mapping_pair(self) -> "WatchlistEntry":
        if self.broker_symbol[:6].upper() != self.symbol:
            raise ValueError("Broker symbol must preserve the watchlist Forex pair")
        return self


class WatchlistUpdateRequest(ScannerModel):
    entries: list[WatchlistEntry] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def require_unique_symbols(self) -> "WatchlistUpdateRequest":
        symbols = [entry.symbol for entry in self.entries]
        if len(symbols) != len(set(symbols)):
            raise ValueError("Watchlist symbols must be unique")
        return self


class ManualAnalysisRequest(ScannerModel):
    symbol: str = Field(min_length=1, max_length=32)
    timeframe_config: MultiTimeframeConfig | None = None
    analysis_parameters: AnalysisParameters | None = None
    as_of: datetime | None = None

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


class RiskProposal(ScannerModel):
    entry: float = Field(gt=0, allow_inf_nan=False)
    stop_loss: float = Field(gt=0, allow_inf_nan=False)
    take_profit: float = Field(gt=0, allow_inf_nan=False)
    risk_percent: float = Field(gt=0, allow_inf_nan=False)


class SetupCandidate(ScannerModel):
    fingerprint: str = Field(min_length=1, max_length=160)
    symbol: str = Field(min_length=6, max_length=6)
    broker_symbol: str = Field(min_length=1, max_length=32)
    direction: TradeDirection
    detected_at: datetime
    expires_at: datetime
    reason: str
    evidence: dict[str, object]
    analysis_run_id: str


class ConfirmSetupRequest(ScannerModel):
    proposal: RiskProposal
    acknowledge_timeframe_conflicts: bool = False
    confirm: Literal[True]


class SetupSummary(ScannerModel):
    id: str
    symbol: str
    broker_symbol: str
    direction: TradeDirection
    status: SetupStatus
    detected_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    risk_status: RiskStatus | None = None
    proposal: RiskProposal | None = None
    reason: str
    evidence: dict[str, object]


class ScanSymbolResult(ScannerModel):
    symbol: str
    broker_symbol: str
    analysis: MultiTimeframeAnalysis | None = None
    setup: SetupSummary | None = None
    error: str | None = None

    @model_validator(mode="after")
    def require_analysis_or_error(self) -> "ScanSymbolResult":
        if (self.analysis is None) == (self.error is None):
            raise ValueError("Each scan result must contain exactly one of analysis or error")
        return self


class ScanResponse(ScannerModel):
    id: str
    status: AnalysisStatus
    scanned_at: datetime
    completed_at: datetime
    results: list[ScanSymbolResult]
    setups_detected: int = Field(ge=0)


class ManualAnalysisResponse(ScannerModel):
    analysis_run_id: str
    analysis: MultiTimeframeAnalysis
    setup: SetupSummary | None = None


class ScannerStatusResponse(ScannerModel):
    enabled: bool
    running: bool
    interval_minutes: int = Field(ge=1)
    last_started_at: datetime | None = None
    last_completed_at: datetime | None = None
    last_error: str | None = None
    completed_scans: int = Field(ge=0)
    active_setups: int = Field(ge=0)


class SetupStatusEvent(ScannerModel):
    status: SetupStatus
    previous_status: SetupStatus | None = None
    happened_at: datetime
    reason: str
    proposal: RiskProposal | None = None
    risk_assessment: RiskAssessmentResult | None = None


class SetupHistoryItem(SetupSummary):
    events: list[SetupStatusEvent]


class SetupHistoryResponse(ScannerModel):
    setups: list[SetupHistoryItem]
    limit: int
    offset: int


class SetupConfirmationResponse(ScannerModel):
    setup: SetupSummary
    risk_assessment: RiskAssessmentResult
