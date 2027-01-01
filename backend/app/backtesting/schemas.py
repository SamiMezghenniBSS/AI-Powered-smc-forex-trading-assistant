from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.analysis.multi_timeframe_schemas import (
    MultiTimeframeStatus,
    TimeframeConflict,
)
from app.analysis.smc_schemas import BreakType, StructureDirection
from app.core.multi_timeframe_config import MultiTimeframeConfig
from app.market_data.models import TimeFrame
from app.market_data.symbols import normalize_mt5_symbol
from app.risk.schemas import (
    AccountRiskInformation,
    BrokerSymbolSpecifications,
    RiskAssessmentResult,
    TradeDirection,
)


class BacktestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class BacktestRequest(BacktestModel):
    symbol: str = Field(min_length=1, max_length=32)
    start: datetime
    end: datetime
    timeframe_config: MultiTimeframeConfig = Field(default_factory=MultiTimeframeConfig)
    risk_percent: float = Field(gt=0, le=100, allow_inf_nan=False)
    account: AccountRiskInformation
    symbol_specifications: BrokerSymbolSpecifications
    target_risk_reward_ratio: float = Field(gt=0, allow_inf_nan=False)
    spread_price: float = Field(ge=0, allow_inf_nan=False)
    slippage_price: float = Field(ge=0, allow_inf_nan=False)
    commission_per_lot_per_side: float = Field(ge=0, allow_inf_nan=False)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return normalize_mt5_symbol(value)

    @field_validator("start", "end")
    @classmethod
    def normalize_timestamps(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Backtest range timestamps must include a timezone")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_range_and_risk_inputs(self) -> "BacktestRequest":
        if self.start >= self.end:
            raise ValueError("Backtest start must be before end")
        if (
            self.timeframe_config.confirmation_timeframe
            not in self.timeframe_config.requested_timeframes
        ):
            raise ValueError("The confirmation timeframe must be included for replay")
        if self.account.captured_at > self.start:
            raise ValueError("Account information must be captured no later than backtest start")
        if self.symbol_specifications.captured_at > self.start:
            raise ValueError(
                "Symbol specifications must be captured no later than backtest start"
            )
        return self


class SetupStatus(str, Enum):
    VALIDATED = "VALIDATED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class TradeOutcome(str, Enum):
    WIN = "WIN"
    LOSS = "LOSS"
    BREAKEVEN = "BREAKEVEN"


class ExitReason(str, Enum):
    STOP_LOSS = "STOP_LOSS"
    TAKE_PROFIT = "TAKE_PROFIT"
    END_OF_DATA = "END_OF_DATA"


class BacktestSetup(BacktestModel):
    id: str
    symbol: str
    timeframe: TimeFrame
    source: str
    setup_type: BreakType
    direction: TradeDirection
    signal_timestamp: datetime
    signal_close: float = Field(gt=0, allow_inf_nan=False)
    evidence: str
    multi_timeframe_status: MultiTimeframeStatus
    timeframe_directions: dict[str, StructureDirection | None]
    multi_timeframe_conflicts: list[TimeframeConflict]
    multi_timeframe_evidence: list[str]
    stop_loss: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    take_profit: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    risk_assessment: RiskAssessmentResult
    status: SetupStatus
    rejection_reasons: list[str]
    position_size_lots: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    trade_id: str | None = None


class BacktestTrade(BacktestModel):
    id: str
    setup_id: str
    symbol: str
    timeframe: TimeFrame
    setup_type: BreakType
    direction: TradeDirection
    entry_timestamp: datetime
    entry_price: float = Field(gt=0, allow_inf_nan=False)
    exit_timestamp: datetime
    exit_price: float = Field(gt=0, allow_inf_nan=False)
    exit_reason: ExitReason
    outcome: TradeOutcome
    position_size_lots: float = Field(gt=0, allow_inf_nan=False)
    gross_profit_loss: float = Field(
        allow_inf_nan=False,
        description="Profit/loss using simulated fills, before commission.",
    )
    transaction_costs: float = Field(
        ge=0,
        allow_inf_nan=False,
        description=(
            "Commission charged on entry and exit; spread and slippage are "
            "already reflected in the simulated fill prices."
        ),
    )
    net_profit_loss: float = Field(allow_inf_nan=False)
    planned_risk_reward_ratio: float = Field(gt=0, allow_inf_nan=False)
    duration_minutes: float = Field(ge=0, allow_inf_nan=False)


class BacktestMetrics(BacktestModel):
    total_setups: int = Field(ge=0)
    validated_setups: int = Field(ge=0)
    rejected_setups: int = Field(ge=0)
    expired_setups: int = Field(ge=0)
    simulated_trades: int = Field(ge=0)
    winning_trades: int = Field(ge=0)
    losing_trades: int = Field(ge=0)
    win_rate_percent: float | None = Field(default=None, allow_inf_nan=False)
    net_profit_loss: float = Field(allow_inf_nan=False)
    maximum_drawdown: float = Field(
        ge=0,
        allow_inf_nan=False,
        description="Peak-to-trough drawdown in the configured account currency.",
    )
    average_risk_reward: float | None = Field(default=None, allow_inf_nan=False)
    expectancy: float | None = Field(default=None, allow_inf_nan=False)
    profit_factor: float | None = Field(default=None, allow_inf_nan=False)
    average_trade_duration_minutes: float | None = Field(
        default=None, allow_inf_nan=False
    )


class EquityPoint(BacktestModel):
    timestamp: datetime
    equity: float = Field(allow_inf_nan=False)
    trade_id: str | None = None


class HistoricalDataRange(BacktestModel):
    source: str
    first_candle_open: datetime
    last_candle_close: datetime
    candle_count: int = Field(ge=1)


class ExecutionAssumptions(BacktestModel):
    price_data_basis: str = "Historical OHLC is treated as bid-price data."
    entry_rule: str = (
        "Enter at the next execution-timeframe candle open; long entries pay "
        "the full configured spread and both directions incur adverse slippage."
    )
    exit_rule: str = (
        "Stop/target levels are checked against closed historical OHLC ranges; "
        "stop fills include adverse slippage."
    )
    same_candle_collision_rule: str = (
        "If stop loss and take profit are both touched in one candle, stop loss "
        "is assumed first."
    )
    spread_price: float = Field(ge=0, allow_inf_nan=False)
    slippage_price: float = Field(ge=0, allow_inf_nan=False)
    commission_per_lot_per_side: float = Field(ge=0, allow_inf_nan=False)
    transaction_cost_basis: str = (
        "Commission is charged per lot on entry and exit; spread/slippage are "
        "modeled as adverse fill prices."
    )
    position_size_rule: str = (
        "The shared risk-engine size is reduced, never increased, to account for "
        "configured slippage and round-turn commission within the supplied risk budget."
    )


class BacktestConfiguration(BacktestModel):
    symbol: str
    start: datetime
    end: datetime
    timeframe_config: MultiTimeframeConfig
    risk_percent: float
    target_risk_reward_ratio: float
    starting_balance: float
    account_currency: str
    symbol_specifications: BrokerSymbolSpecifications


class BacktestReport(BacktestModel):
    report_id: str
    created_at: datetime
    configuration: BacktestConfiguration
    historical_data_range: dict[TimeFrame, HistoricalDataRange]
    execution_assumptions: ExecutionAssumptions
    metrics: BacktestMetrics
    results_by_symbol: dict[str, BacktestMetrics]
    results_by_timeframe: dict[str, BacktestMetrics]
    results_by_setup_type: dict[str, BacktestMetrics]
    setups: list[BacktestSetup]
    trades: list[BacktestTrade]
    equity_curve: list[EquityPoint]
    limitations: list[str]
