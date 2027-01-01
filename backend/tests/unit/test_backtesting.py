from asyncio import run
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.analysis.services.smc_engine import SMCAnalysisEngine
from app.analysis.smc_schemas import SMCConfig, SwingConfig
from app.backtesting.dependencies import get_backtesting_service
from app.backtesting.schemas import BacktestRequest, ExitReason, SetupStatus
from app.backtesting.service import (
    HistoricalBacktestingService,
    calculate_gross_pnl,
    commission_adjusted_size,
    entry_fill,
    resolve_bar,
)
from app.core.multi_timeframe_config import MultiTimeframeConfig
from app.core.project_config import load_trading_config
from app.market_data.models import (
    OhlcCandle,
    TimeFrame,
)
from app.market_data.timeframes import timeframe_duration
from app.main import app
from app.risk.engine import RiskManagementEngine
from app.risk.schemas import (
    AccountRiskInformation,
    BrokerSymbolSpecifications,
    RiskAssessmentRequest,
    TradeDirection,
)

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
END = START + timedelta(hours=4)
NOW = END + timedelta(hours=1)


def create_request(**overrides: object) -> BacktestRequest:
    config = MultiTimeframeConfig(minimum_candles=4)
    values: dict[str, object] = {
        "symbol": "EURUSD",
        "start": START,
        "end": END,
        "timeframe_config": config,
        "risk_percent": 0.5,
        "target_risk_reward_ratio": 2,
        "spread_price": 0.0001,
        "slippage_price": 0,
        "commission_per_lot_per_side": 0,
        "account": AccountRiskInformation(
            balance=10_000,
            currency="USD",
            captured_at=START - timedelta(minutes=1),
            source="test fixture",
        ),
        "symbol_specifications": BrokerSymbolSpecifications(
            contract_size=100_000,
            tick_size=0.0001,
            tick_value_per_lot=1,
            tick_value_currency="USD",
            volume_step=0.01,
            minimum_volume=0.01,
            maximum_volume=100,
            captured_at=START - timedelta(minutes=1),
            source="test fixture",
        ),
    }
    values.update(overrides)
    return BacktestRequest.model_validate(values)


def make_candles(
    timeframe: TimeFrame,
    count: int,
    add_incomplete: bool = False,
) -> list[OhlcCandle]:
    interval = timeframe_duration(timeframe)
    candles = [
        OhlcCandle(
            symbol="EURUSD",
            timeframe=timeframe,
            timestamp=START + interval * index,
            open=1.1,
            high=1.1001,
            low=1.0999,
            close=1.1,
            volume=10,
        )
        for index in range(count)
    ]
    if add_incomplete:
        candles.append(
            OhlcCandle(
                symbol="EURUSD",
                timeframe=timeframe,
                timestamp=END,
                open=1.1,
                high=1.1001,
                low=1.0999,
                close=1.1,
                volume=10,
            )
        )
    return candles


class FixtureMarketData:
    name = "deterministic-fixture"

    def __init__(self) -> None:
        self.candles = {
            TimeFrame.H4: make_candles(TimeFrame.H4, 1),
            TimeFrame.H1: make_candles(TimeFrame.H1, 4),
            TimeFrame.M15: make_candles(TimeFrame.M15, 16),
            TimeFrame.M5: make_candles(TimeFrame.M5, 48, add_incomplete=True),
        }

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> list[OhlcCandle]:
        return [
            candle
            for candle in self.candles[timeframe]
            if start <= candle.timestamp <= end
        ]


class BreakFixtureMarketData(FixtureMarketData):
    def __init__(self) -> None:
        super().__init__()
        pattern = [
            (1.100, 1.102, 1.099, 1.101),
            (1.102, 1.106, 1.100, 1.104),
            (1.100, 1.103, 1.095, 1.101),
            (1.102, 1.109, 1.098, 1.106),
            (1.099, 1.104, 1.097, 1.100),
            (1.106, 1.108, 1.100, 1.105),
            (1.105, 1.112, 1.100, 1.111),
            (1.110, 1.113, 1.104, 1.108),
        ]
        bars = [
            OhlcCandle(
                symbol="EURUSD",
                timeframe=TimeFrame.M5,
                timestamp=START + timedelta(minutes=5 * index),
                open=prices[0],
                high=prices[1],
                low=prices[2],
                close=prices[3],
                volume=10,
            )
            for index, prices in enumerate(pattern)
        ]
        bars.extend(make_candles(TimeFrame.M5, 48 - len(bars))[0:])
        for index in range(len(pattern), len(bars)):
            bars[index] = bars[index].model_copy(
                update={
                    "timestamp": START + timedelta(minutes=5 * index),
                    "open": 1.100,
                    "high": 1.101,
                    "low": 1.099,
                    "close": 1.100,
                }
            )
        self.candles[TimeFrame.M5] = bars


class RecordingSMCEngine(SMCAnalysisEngine):
    def __init__(self) -> None:
        super().__init__()
        self.cutoffs: list[datetime] = []

    def analyze(self, symbol, timeframe, candles, source, as_of):
        assert all(
            candle.timestamp + timeframe_duration(timeframe) <= as_of
            for candle in candles
        )
        assert all(candle.timestamp + timeframe_duration(timeframe) <= END for candle in candles)
        self.cutoffs.append(as_of)
        return super().analyze(symbol, timeframe, candles, source, as_of)


def make_service(engine: SMCAnalysisEngine | None = None) -> HistoricalBacktestingService:
    return HistoricalBacktestingService(
        FixtureMarketData(),
        engine or SMCAnalysisEngine(),
        RiskManagementEngine(
            load_trading_config().risk_limits,
            clock=lambda: NOW,
        ),
        clock=lambda: NOW,
    )


def test_detected_setup_is_recorded_when_multitimeframe_evidence_rejects_it() -> None:
    service = HistoricalBacktestingService(
        BreakFixtureMarketData(),
        SMCAnalysisEngine(
            SMCConfig(swings=SwingConfig(left_bars=1, right_bars=1))
        ),
        RiskManagementEngine(
            load_trading_config().risk_limits,
            clock=lambda: NOW,
        ),
        clock=lambda: NOW,
    )
    report = run(service.run(create_request()))

    assert report.metrics.total_setups == 1
    assert report.metrics.validated_setups == 0
    assert report.metrics.rejected_setups == 1
    assert report.metrics.simulated_trades == 0
    assert report.setups[0].status == SetupStatus.REJECTED
    assert report.setups[0].risk_assessment.status.value == "VALID"
    assert any(
        "Multi-timeframe analysis" in reason
        for reason in report.setups[0].rejection_reasons
    )


def test_replay_engine_only_sees_closed_prefix_and_ignores_incomplete_candle() -> None:
    engine = RecordingSMCEngine()
    report = run(make_service(engine).run(create_request()))

    assert engine.cutoffs
    assert report.historical_data_range[TimeFrame.M5].candle_count == 48
    assert report.historical_data_range[TimeFrame.M5].last_candle_close == END
    assert report.historical_data_range[TimeFrame.M5].source == "deterministic-fixture"


def test_backtest_accepts_historical_data_older_than_live_staleness_window() -> None:
    historical_now = NOW + timedelta(days=30)
    service = HistoricalBacktestingService(
        FixtureMarketData(),
        SMCAnalysisEngine(),
        RiskManagementEngine(
            load_trading_config().risk_limits,
            clock=lambda: historical_now,
        ),
        clock=lambda: historical_now,
    )

    report = run(service.run(create_request()))

    assert report.historical_data_range[TimeFrame.M5].last_candle_close == END


def test_spread_slippage_and_commission_reduce_simulated_profit() -> None:
    candle = OhlcCandle(
        symbol="EURUSD",
        timeframe=TimeFrame.M5,
        timestamp=START,
        open=1.1,
        high=1.101,
        low=1.099,
        close=1.1,
    )
    no_costs = create_request(
        spread_price=0,
        slippage_price=0,
        commission_per_lot_per_side=0,
    )
    with_costs = create_request(
        spread_price=0.0001,
        slippage_price=0.00002,
        commission_per_lot_per_side=2,
    )
    plain_entry = entry_fill(candle, TradeDirection.LONG, no_costs)
    costly_entry = entry_fill(candle, TradeDirection.LONG, with_costs)
    plain_exit = resolve_bar(
        TradeDirection.LONG, 1.09, 1.11, candle.model_copy(update={"high": 1.12}),
        no_costs,
    )
    costly_exit = resolve_bar(
        TradeDirection.LONG, 1.09, 1.11, candle.model_copy(update={"high": 1.12}),
        with_costs,
    )
    assert plain_exit is not None and costly_exit is not None
    plain_profit = calculate_gross_pnl(
        TradeDirection.LONG, plain_entry, plain_exit[0], 1, no_costs
    )
    costly_profit = calculate_gross_pnl(
        TradeDirection.LONG, costly_entry, costly_exit[0], 1, with_costs
    ) - 4
    assert costly_entry > plain_entry
    assert costly_profit < plain_profit


def test_commission_reduces_position_size_without_exceeding_risk_budget() -> None:
    request = create_request(commission_per_lot_per_side=2)
    assessment = RiskManagementEngine(
        load_trading_config().risk_limits,
        clock=lambda: NOW,
    ).validate(
        RiskAssessmentRequest(
            symbol="EURUSD",
            direction=TradeDirection.LONG,
            entry=1.1,
            stop_loss=1.09,
            take_profit=1.12,
            risk_percent=0.5,
            daily_risk_used_percent=0,
            current_theoretical_positions=0,
            account=request.account,
            symbol_specifications=request.symbol_specifications,
            as_of=START,
        )
    )

    adjusted = commission_adjusted_size(assessment, request, 1.1, 1.09)

    assert assessment.theoretical_position_size is not None
    assert adjusted is not None
    assert adjusted < assessment.theoretical_position_size


def test_stop_and_target_rules_and_conservative_same_bar_collision() -> None:
    request = create_request()
    both_hit = OhlcCandle(
        symbol="EURUSD",
        timeframe=TimeFrame.M5,
        timestamp=START,
        open=1.1,
        high=1.12,
        low=1.08,
        close=1.1,
    )
    target_only = both_hit.model_copy(update={"low": 1.095})

    assert resolve_bar(
        TradeDirection.LONG, 1.09, 1.11, both_hit, request
    ) == (1.09, ExitReason.STOP_LOSS)
    assert resolve_bar(
        TradeDirection.LONG, 1.09, 1.11, target_only, request
    ) == (1.11, ExitReason.TAKE_PROFIT)


def test_backtest_results_are_reproducible() -> None:
    service = make_service()
    request = create_request()
    first = run(service.run(request))
    second = run(service.run(request))

    assert first.metrics == second.metrics
    assert first.trades == second.trades
    assert first.setups == second.setups


def test_backtesting_api_runs_and_retrieves_structured_report() -> None:
    service = make_service()
    app.dependency_overrides[get_backtesting_service] = lambda: service
    try:
        client = TestClient(app)
        run_response = client.post(
            "/api/v1/backtesting/run",
            json=create_request().model_dump(mode="json"),
        )
        report_id = run_response.json()["report_id"]
        report_response = client.get(
            f"/api/v1/backtesting/reports/{report_id}"
        )
    finally:
        app.dependency_overrides.clear()

    assert run_response.status_code == 200
    assert run_response.json()["metrics"]["total_setups"] == 0
    assert report_response.status_code == 200
    assert report_response.json()["report_id"] == report_id
