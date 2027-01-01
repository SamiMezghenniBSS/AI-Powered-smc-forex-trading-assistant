import asyncio
from collections import OrderedDict, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_FLOOR
from math import isfinite
from uuid import uuid4

from app.analysis.multi_timeframe_schemas import MultiTimeframeStatus
from app.analysis.services.multi_timeframe import MultiTimeframeAnalysisService
from app.analysis.services.smc_engine import SMCAnalysisEngine
from app.analysis.smc_schemas import (
    StructureBreak,
    StructureDirection,
    SwingPoint,
    SwingType,
)
from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.interfaces.provider import MarketDataProvider
from app.market_data.models import (
    HistoricalDataResponse,
    MarketDataStatus,
    OhlcCandle,
    TimeFrame,
)
from app.market_data.timeframes import timeframe_duration
from app.market_data.validation import validate_candle_sequence
from app.risk.engine import RiskManagementEngine
from app.risk.schemas import (
    RiskAssessmentRequest,
    RiskAssessmentResult,
    RiskStatus,
    TradeDirection,
)

from app.backtesting.schemas import (
    BacktestConfiguration,
    BacktestMetrics,
    BacktestReport,
    BacktestSetup,
    BacktestTrade,
    EquityPoint,
    ExecutionAssumptions,
    ExitReason,
    HistoricalDataRange,
    SetupStatus,
    TradeOutcome,
)
from app.backtesting.schemas import BacktestRequest


@dataclass
class PendingSetup:
    report: BacktestSetup
    event: StructureBreak
    risk_percent: float
    signal_direction: TradeDirection


@dataclass
class OpenPosition:
    setup: BacktestSetup
    entry_timestamp: datetime
    entry_price: float
    stop_loss: float
    take_profit: float
    lots: float
    risk_reward: float


class HistoricalBacktestingService:
    """Chronological, closed-candle replay using the shared SMC and risk engines."""

    def __init__(
        self,
        market_data: MarketDataProvider,
        smc_engine: SMCAnalysisEngine,
        risk_engine: RiskManagementEngine,
        clock: Callable[[], datetime] | None = None,
        report_limit: int = 100,
    ) -> None:
        self.market_data = market_data
        self.smc_engine = smc_engine
        self.risk_engine = risk_engine
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._reports: OrderedDict[str, BacktestReport] = OrderedDict()
        self._report_limit = report_limit

    async def run(self, request: BacktestRequest) -> BacktestReport:
        now = normalize_utc(self._clock(), "current time")
        if request.end > now:
            raise InvalidMarketDataError("Backtest end cannot be in the future")

        timeframes = tuple(
            dict.fromkeys(
                (*request.timeframe_config.requested_timeframes,
                 request.timeframe_config.confirmation_timeframe)
            )
        )
        candles_by_timeframe, data_range, sources = await self._load_history(
            request, timeframes
        )
        execution_timeframe = request.timeframe_config.confirmation_timeframe
        execution_candles = candles_by_timeframe[execution_timeframe]
        replay_market_data = ReplayMarketData(
            candles_by_timeframe, sources, request.symbol, now
        )
        multi_timeframe = MultiTimeframeAnalysisService(
            replay_market_data,
            self.smc_engine,
            request.timeframe_config,
            clock=lambda: now,
        )

        setups: list[BacktestSetup] = []
        trades: list[BacktestTrade] = []
        equity_curve = [
            EquityPoint(timestamp=request.start, equity=request.account.balance)
        ]
        used_event_ids: set[str] = set()
        pending: dict[int, list[PendingSetup]] = defaultdict(list)
        open_positions: list[OpenPosition] = []
        daily_risk_used: dict[date, float] = defaultdict(float)
        equity = request.account.balance

        for index, candle in enumerate(execution_candles):
            self._enter_pending(
                index,
                candle,
                pending,
                open_positions,
                setups,
                daily_risk_used,
                request,
            )
            closed, remaining = self._resolve_positions(
                open_positions,
                candle,
                request,
                end_of_data=False,
            )
            open_positions = remaining
            for trade in closed:
                trades.append(trade)
                equity += trade.net_profit_loss
                equity_curve.append(
                    EquityPoint(
                        timestamp=trade.exit_timestamp,
                        equity=equity,
                        trade_id=trade.id,
                    )
                )

            cutoff = candle.timestamp + timeframe_duration(execution_timeframe)
            window_start = max(
                0,
                index + 1 - request.timeframe_config.history_candles,
            )
            prefix = execution_candles[window_start : index + 1]
            result = self.smc_engine.analyze(
                request.symbol,
                execution_timeframe,
                prefix,
                sources[execution_timeframe],
                cutoff,
            )
            current_events = [
                event
                for event in result.structure_breaks.events
                if event.confirmation_timestamp == cutoff
                and event.id not in used_event_ids
            ]
            for event in current_events:
                used_event_ids.add(event.id)
                setup = await self._evaluate_setup(
                    event,
                    index,
                    multi_timeframe,
                    result.swings.swings,
                    open_positions,
                    daily_risk_used,
                    request,
                )
                setups.append(setup.report)
                if setup.report.status == SetupStatus.VALIDATED:
                    pending[index + 1].append(setup)

        # A setup on the final bar has no later open at which it could be entered.
        for later_index in sorted(pending):
            for item in pending[later_index]:
                self._replace_setup(
                    setups,
                    item.report.id,
                    status=SetupStatus.EXPIRED,
                    rejection_reasons=[
                        "No subsequent execution candle is available for entry."
                    ],
                )

        if execution_candles and open_positions:
            last_candle = execution_candles[-1]
            closed, _ = self._resolve_positions(
                open_positions,
                last_candle,
                request,
                end_of_data=True,
            )
            for trade in closed:
                trades.append(trade)
                equity += trade.net_profit_loss
                equity_curve.append(
                    EquityPoint(
                        timestamp=trade.exit_timestamp,
                        equity=equity,
                        trade_id=trade.id,
                    )
                )

        trades.sort(key=lambda item: item.exit_timestamp)
        setups.sort(key=lambda item: (item.signal_timestamp, item.id))
        metrics = calculate_metrics(setups, trades, request.account.balance)
        report = BacktestReport(
            report_id=str(uuid4()),
            created_at=now,
            configuration=BacktestConfiguration(
                symbol=request.symbol,
                start=request.start,
                end=request.end,
                timeframe_config=request.timeframe_config,
                risk_percent=request.risk_percent,
                target_risk_reward_ratio=request.target_risk_reward_ratio,
                starting_balance=request.account.balance,
                account_currency=request.account.currency,
                symbol_specifications=request.symbol_specifications,
            ),
            historical_data_range=data_range,
            execution_assumptions=ExecutionAssumptions(
                spread_price=request.spread_price,
                slippage_price=request.slippage_price,
                commission_per_lot_per_side=request.commission_per_lot_per_side,
            ),
            metrics=metrics,
            results_by_symbol={
                request.symbol: calculate_metrics(
                    setups, trades, request.account.balance
                )
            },
            results_by_timeframe=group_metrics(
                setups, trades, request.account.balance, "timeframe"
            ),
            results_by_setup_type=group_metrics(
                setups, trades, request.account.balance, "setup_type"
            ),
            setups=setups,
            trades=trades,
            equity_curve=equity_curve,
            limitations=[
                "OHLC data cannot establish the exact intrabar order of prices; "
                "a stop is assumed first when stop and target are both touched.",
                "Entries are simulated at the next execution-timeframe open; "
                "exit timestamps are candle closes because finer-grained data is unavailable.",
                "The configured account and symbol specifications are assumed "
                "constant throughout the requested historical period.",
                "Each accepted entry reserves its full configured risk percentage "
                "against that UTC day's risk cap, regardless of its eventual outcome.",
                "Each SMC snapshot uses only the most recent configured "
                "history_candles bars for its timeframe; older structure is outside "
                "the analysis window.",
                "Position sizing uses the configured starting balance and does "
                "not compound with simulated profits or losses.",
                "Spread, slippage, and commission are fixed configured assumptions; "
                "they do not model changing liquidity or market impact.",
                "The simulation is hypothetical and does not submit, modify, or "
                "close broker orders.",
            ],
        )
        self._store_report(report)
        return report

    async def get_report(self, report_id: str) -> BacktestReport | None:
        report = self._reports.get(report_id)
        if report is not None:
            self._reports.move_to_end(report_id)
        return report

    async def _load_history(
        self,
        request: BacktestRequest,
        timeframes: Sequence[TimeFrame],
    ) -> tuple[
        dict[TimeFrame, list[OhlcCandle]],
        dict[TimeFrame, HistoricalDataRange],
        dict[TimeFrame, str],
    ]:
        responses = await asyncio.gather(
            *[
                self.market_data.get_historical_ohlc(
                    request.symbol,
                    timeframe,
                    request.start,
                    request.end,
                    None,
                )
                for timeframe in timeframes
            ]
        )
        candles_by_timeframe: dict[TimeFrame, list[OhlcCandle]] = {}
        data_range: dict[TimeFrame, HistoricalDataRange] = {}
        sources: dict[TimeFrame, str] = {}
        source = self.market_data.name
        if not source.strip():
            raise InvalidMarketDataError(
                "Historical market-data provider is missing its provenance name"
            )
        for timeframe, fetched in zip(timeframes, responses, strict=True):
            if not isinstance(fetched, (list, tuple)):
                raise InvalidMarketDataError(
                    f"Provider returned malformed {timeframe.value} historical data"
                )
            ordered = validate_candle_sequence(
                fetched,
                timeframe,
                symbol=request.symbol,
                start=request.start,
                end=request.end,
            )
            closed = [
                candle
                for candle in ordered
                if candle.timestamp + timeframe_duration(timeframe) <= request.end
            ]
            if not closed:
                raise InvalidMarketDataError(
                    f"No closed {timeframe.value} candles are available in the requested range"
                )
            candles_by_timeframe[timeframe] = closed
            sources[timeframe] = source
            data_range[timeframe] = HistoricalDataRange(
                source=source,
                first_candle_open=closed[0].timestamp,
                last_candle_close=(
                    closed[-1].timestamp + timeframe_duration(timeframe)
                ),
                candle_count=len(closed),
            )
        return candles_by_timeframe, data_range, sources

    async def _evaluate_setup(
        self,
        event: StructureBreak,
        index: int,
        multi_timeframe: MultiTimeframeAnalysisService,
        confirmed_swings: Sequence[SwingPoint],
        open_positions: list[OpenPosition],
        daily_risk_used: dict[date, float],
        request: BacktestRequest,
    ) -> PendingSetup:
        direction = (
            TradeDirection.LONG
            if event.direction == StructureDirection.BULLISH
            else TradeDirection.SHORT
        )
        stop_type = SwingType.LOW if direction == TradeDirection.LONG else SwingType.HIGH
        available_swings = [
            swing
            for swing in confirmed_swings
            if swing.type == stop_type
            and swing.confirmation_timestamp <= event.candle_timestamp
        ]
        if direction == TradeDirection.LONG:
            eligible = [swing for swing in available_swings if swing.price < event.close]
            stop_loss = (
                max(eligible, key=lambda swing: swing.confirmation_timestamp).price
                if eligible
                else None
            )
        else:
            eligible = [swing for swing in available_swings if swing.price > event.close]
            stop_loss = (
                min(eligible, key=lambda swing: swing.confirmation_timestamp).price
                if eligible
                else None
            )

        setup_id = event.id
        signal_time = event.confirmation_timestamp
        daily_key = signal_time.date()
        rejection_reasons: list[str] = []
        risk_assessment: RiskAssessmentResult
        if stop_loss is None:
            rejection_reasons.append(
                "No already-confirmed opposing swing is available for a stop."
            )
            risk_assessment = self._risk_assessment(
                request,
                direction,
                event.close,
                None,
                None,
                daily_risk_used[daily_key],
                len(open_positions),
                signal_time,
            )
        else:
            risk_distance = abs(event.close - stop_loss)
            take_profit = (
                event.close + risk_distance * request.target_risk_reward_ratio
                if direction == TradeDirection.LONG
                else event.close - risk_distance * request.target_risk_reward_ratio
            )
            risk_assessment = self._risk_assessment(
                request,
                direction,
                event.close,
                stop_loss,
                take_profit,
                daily_risk_used[daily_key],
                len(open_positions),
                signal_time,
            )
            if risk_assessment.status != RiskStatus.VALID:
                rejection_reasons.extend(risk_assessment.rejection_reasons)

        mtf = await multi_timeframe.analyze(request.symbol, as_of=signal_time)
        expected_status = (
            MultiTimeframeStatus.BULLISH_ALIGNMENT
            if direction == TradeDirection.LONG
            else MultiTimeframeStatus.BEARISH_ALIGNMENT
        )
        if mtf.status != expected_status:
            rejection_reasons.append(
                f"Multi-timeframe analysis is {mtf.status.value}, not "
                f"{expected_status.value}."
            )
        confirmation_layer = next(
            (
                layer
                for layer in mtf.timeframes
                if layer.timeframe == request.timeframe_config.confirmation_timeframe
            ),
            None,
        )
        if confirmation_layer is None or confirmation_layer.direction != event.direction:
            rejection_reasons.append(
                "The execution-timeframe structure does not agree with the setup direction."
            )
        if mtf.overview.conflicts:
            conflict_frames = ", ".join(
                item.timeframe.value for item in mtf.overview.conflicts
            )
            rejection_reasons.append(
                f"Multi-timeframe structure conflicts on: {conflict_frames}."
            )
        status = (
            SetupStatus.VALIDATED
            if not rejection_reasons and stop_loss is not None
            else SetupStatus.REJECTED
        )
        report = BacktestSetup(
            id=setup_id,
            symbol=event.symbol,
            timeframe=event.timeframe,
            source=event.source,
            setup_type=event.type,
            direction=direction,
            signal_timestamp=signal_time,
            signal_close=event.close,
            evidence=event.evidence,
            multi_timeframe_status=mtf.status,
            timeframe_directions={
                layer.timeframe.value: layer.direction for layer in mtf.timeframes
            },
            multi_timeframe_conflicts=mtf.overview.conflicts,
            multi_timeframe_evidence=mtf.overview.evidence,
            stop_loss=stop_loss,
            take_profit=(
                event.close + abs(event.close - stop_loss) * request.target_risk_reward_ratio
                if direction == TradeDirection.LONG and stop_loss is not None
                else event.close - abs(event.close - stop_loss) * request.target_risk_reward_ratio
                if stop_loss is not None
                else None
            ),
            risk_assessment=risk_assessment,
            status=status,
            rejection_reasons=rejection_reasons,
        )
        return PendingSetup(report, event, request.risk_percent, direction)

    def _risk_assessment(
        self,
        request: BacktestRequest,
        direction: TradeDirection,
        entry: float,
        stop_loss: float | None,
        take_profit: float | None,
        daily_used: float,
        active_positions: int,
        as_of: datetime,
    ) -> RiskAssessmentResult:
        return self.risk_engine.validate(
            RiskAssessmentRequest(
                symbol=request.symbol,
                direction=direction,
                entry=entry,
                stop_loss=stop_loss,
                take_profit=take_profit,
                risk_percent=request.risk_percent,
                daily_risk_used_percent=daily_used,
                current_theoretical_positions=active_positions,
                account=request.account,
                symbol_specifications=request.symbol_specifications,
                as_of=as_of,
            )
        )

    def _enter_pending(
        self,
        index: int,
        candle: OhlcCandle,
        pending: dict[int, list[PendingSetup]],
        open_positions: list[OpenPosition],
        setups: list[BacktestSetup],
        daily_risk_used: dict[date, float],
        request: BacktestRequest,
    ) -> None:
        for item in pending.pop(index, []):
            direction = item.signal_direction
            fill = entry_fill(candle, direction, request)
            setup = item.report
            stop = setup.stop_loss
            target = setup.take_profit
            if stop is None or target is None:
                self._replace_setup(
                    setups,
                    setup.id,
                    status=SetupStatus.REJECTED,
                    rejection_reasons=["Validated setup is missing stop or target levels."],
                )
                continue
            if not isfinite(fill) or fill <= 0:
                self._replace_setup(
                    setups, setup.id, status=SetupStatus.EXPIRED,
                    rejection_reasons=["Next-candle entry price is invalid after execution costs."]
                )
                continue
            invalid_fill = (
                fill <= stop or fill >= target
                if direction == TradeDirection.LONG
                else fill >= stop or fill <= target
            )
            if invalid_fill:
                self._replace_setup(
                    setups,
                    setup.id,
                    status=SetupStatus.EXPIRED,
                    rejection_reasons=[
                        "Next-candle open is outside the planned entry/stop/target range."
                    ],
                )
                continue
            assessment_stop, assessment_target = execution_risk_levels(
                direction, stop, target, request.slippage_price
            )
            assessment = self._risk_assessment(
                request,
                direction,
                fill,
                assessment_stop,
                assessment_target,
                daily_risk_used[candle.timestamp.date()],
                len(open_positions),
                candle.timestamp,
            )
            if assessment.status != RiskStatus.VALID:
                self._replace_setup(
                    setups,
                    setup.id,
                    status=SetupStatus.REJECTED,
                    risk_assessment=assessment,
                    rejection_reasons=assessment.rejection_reasons
                    or ["Risk validation failed at the next-candle entry."],
                )
                continue
            if assessment.theoretical_position_size is None:
                self._replace_setup(
                    setups,
                    setup.id,
                    status=SetupStatus.REJECTED,
                    risk_assessment=assessment,
                    rejection_reasons=["Risk engine did not provide a position size."],
                )
                continue
            lots = commission_adjusted_size(
                assessment,
                request,
                fill,
                assessment_stop,
            )
            if lots is None:
                self._replace_setup(
                    setups,
                    setup.id,
                    status=SetupStatus.REJECTED,
                    risk_assessment=assessment,
                    rejection_reasons=[
                        "Minimum broker volume exceeds the risk budget after commission."
                    ],
                )
                continue

            updated = self._replace_setup(
                setups,
                setup.id,
                status=SetupStatus.VALIDATED,
                risk_assessment=assessment,
                rejection_reasons=[],
                position_size_lots=lots,
                trade_id=f"TRADE:{setup.id}",
            )
            daily_risk_used[candle.timestamp.date()] += item.risk_percent
            open_positions.append(
                OpenPosition(
                    setup=updated,
                    entry_timestamp=candle.timestamp,
                    entry_price=fill,
                    stop_loss=stop,
                    take_profit=target,
                    lots=lots,
                    risk_reward=assessment.risk_reward_ratio
                    or request.target_risk_reward_ratio,
                )
            )

    def _resolve_positions(
        self,
        positions: list[OpenPosition],
        candle: OhlcCandle,
        request: BacktestRequest,
        end_of_data: bool,
    ) -> tuple[list[BacktestTrade], list[OpenPosition]]:
        closed: list[BacktestTrade] = []
        remaining: list[OpenPosition] = []
        for position in positions:
            exit_result = resolve_bar(
                position.setup.direction,
                position.stop_loss,
                position.take_profit,
                candle,
                request,
                end_of_data,
            )
            if exit_result is None:
                remaining.append(position)
                continue
            exit_price, reason = exit_result
            gross = calculate_gross_pnl(
                position.setup.direction,
                position.entry_price,
                exit_price,
                position.lots,
                request,
            )
            commission = (
                position.lots * request.commission_per_lot_per_side * 2
            )
            net = gross - commission
            outcome = (
                TradeOutcome.WIN
                if net > 0
                else TradeOutcome.LOSS
                if net < 0
                else TradeOutcome.BREAKEVEN
            )
            close_time = candle.timestamp + timeframe_duration(candle.timeframe)
            closed.append(
                BacktestTrade(
                    id=f"TRADE:{position.setup.id}",
                    setup_id=position.setup.id,
                    symbol=position.setup.symbol,
                    timeframe=position.setup.timeframe,
                    setup_type=position.setup.setup_type,
                    direction=position.setup.direction,
                    entry_timestamp=position.entry_timestamp,
                    entry_price=position.entry_price,
                    exit_timestamp=close_time,
                    exit_price=exit_price,
                    exit_reason=reason,
                    outcome=outcome,
                    position_size_lots=position.lots,
                    gross_profit_loss=gross,
                    transaction_costs=commission,
                    net_profit_loss=net,
                    planned_risk_reward_ratio=position.risk_reward,
                    duration_minutes=(close_time - position.entry_timestamp).total_seconds() / 60,
                )
            )
        return closed, remaining

    @staticmethod
    def _replace_setup(
        setups: list[BacktestSetup],
        setup_id: str,
        **changes: object,
    ) -> BacktestSetup:
        for index, item in enumerate(setups):
            if item.id == setup_id:
                updated = item.model_copy(update=changes)
                setups[index] = updated
                return updated
        raise ValueError(f"Unknown backtest setup: {setup_id}")

    def _store_report(self, report: BacktestReport) -> None:
        self._reports[report.report_id] = report
        self._reports.move_to_end(report.report_id)
        while len(self._reports) > self._report_limit:
            self._reports.popitem(last=False)


class ReplayMarketData:
    def __init__(
        self,
        candles: dict[TimeFrame, list[OhlcCandle]],
        sources: dict[TimeFrame, str],
        symbol: str,
        retrieved_at: datetime,
    ) -> None:
        self.candles = candles
        self.sources = sources
        self.symbol = symbol
        self.retrieved_at = retrieved_at

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> HistoricalDataResponse:
        values = [
            candle
            for candle in self.candles.get(timeframe, [])
            if candle.symbol == symbol
            and candle.timestamp >= start
            and candle.timestamp + timeframe_duration(timeframe) <= end
        ]
        if limit is not None:
            values = values[-limit:]
        status = MarketDataStatus.AVAILABLE if values else MarketDataStatus.DATA_UNAVAILABLE
        return HistoricalDataResponse(
            status=status,
            symbol=symbol,
            timeframe=timeframe,
            candles=values,
            provider=self.sources.get(timeframe, "unknown"),
            retrieved_at=self.retrieved_at,
            reason=None if values else "No closed candles exist at this replay cutoff.",
        )


def entry_fill(
    candle: OhlcCandle,
    direction: TradeDirection,
    request: BacktestRequest,
) -> float:
    if direction == TradeDirection.LONG:
        return candle.open + request.spread_price + request.slippage_price
    return candle.open - request.slippage_price


def execution_risk_levels(
    direction: TradeDirection,
    stop_loss: float,
    take_profit: float,
    slippage_price: float,
) -> tuple[float, float]:
    if direction == TradeDirection.LONG:
        return stop_loss - slippage_price, take_profit - slippage_price
    return stop_loss + slippage_price, take_profit + slippage_price


def commission_adjusted_size(
    assessment: RiskAssessmentResult,
    request: BacktestRequest,
    entry: float,
    effective_stop: float,
) -> float | None:
    proposed = assessment.theoretical_position_size
    budget = assessment.theoretical_risk_budget
    commission = request.commission_per_lot_per_side
    if proposed is None or budget is None:
        return None
    if commission == 0:
        return proposed

    specs = request.symbol_specifications
    distance = abs(entry - effective_stop)
    price_risk_per_lot = distance / specs.tick_size * specs.tick_value_per_lot
    total_risk_per_lot = price_risk_per_lot + commission * 2
    if not isfinite(total_risk_per_lot) or total_risk_per_lot <= 0:
        return None

    raw_lots = min(proposed, budget / total_risk_per_lot)
    steps = (
        Decimal(str(raw_lots)) / Decimal(str(specs.volume_step))
    ).to_integral_value(rounding=ROUND_FLOOR)
    lots = float(steps * Decimal(str(specs.volume_step)))
    if lots < specs.minimum_volume:
        return None
    return min(lots, specs.maximum_volume)


def resolve_bar(
    direction: TradeDirection,
    stop_loss: float,
    take_profit: float,
    candle: OhlcCandle,
    request: BacktestRequest,
    end_of_data: bool = False,
) -> tuple[float, ExitReason] | None:
    spread = request.spread_price
    slippage = request.slippage_price
    if end_of_data:
        exit_price = (
            candle.close - slippage
            if direction == TradeDirection.LONG
            else candle.close + spread + slippage
        )
        return exit_price, ExitReason.END_OF_DATA

    if direction == TradeDirection.LONG:
        if candle.open <= stop_loss:
            return candle.open - slippage, ExitReason.STOP_LOSS
        if candle.open >= take_profit:
            return take_profit - slippage, ExitReason.TAKE_PROFIT
        stop_hit = candle.low <= stop_loss
        target_hit = candle.high >= take_profit
        if stop_hit:
            return stop_loss - slippage, ExitReason.STOP_LOSS
        if target_hit:
            return take_profit - slippage, ExitReason.TAKE_PROFIT
    else:
        ask_open = candle.open + spread
        if ask_open >= stop_loss:
            return ask_open + slippage, ExitReason.STOP_LOSS
        if ask_open <= take_profit:
            return take_profit + slippage, ExitReason.TAKE_PROFIT
        stop_hit = candle.high + spread >= stop_loss
        target_hit = candle.low + spread <= take_profit
        if stop_hit:
            return stop_loss + slippage, ExitReason.STOP_LOSS
        if target_hit:
            return take_profit + slippage, ExitReason.TAKE_PROFIT
    return None


def calculate_gross_pnl(
    direction: TradeDirection,
    entry: float,
    exit_price: float,
    lots: float,
    request: BacktestRequest,
) -> float:
    specs = request.symbol_specifications
    price_change = (
        exit_price - entry
        if direction == TradeDirection.LONG
        else entry - exit_price
    )
    return price_change / specs.tick_size * specs.tick_value_per_lot * lots


def calculate_metrics(
    setups: Sequence[BacktestSetup],
    trades: Sequence[BacktestTrade],
    initial_balance: float,
) -> BacktestMetrics:
    winners = [trade for trade in trades if trade.net_profit_loss > 0]
    losers = [trade for trade in trades if trade.net_profit_loss < 0]
    net = sum(trade.net_profit_loss for trade in trades)
    gross_profit = sum(trade.net_profit_loss for trade in winners)
    gross_loss = abs(sum(trade.net_profit_loss for trade in losers))
    equity = initial_balance
    peak = initial_balance
    drawdown = 0.0
    for trade in sorted(trades, key=lambda item: item.exit_timestamp):
        equity += trade.net_profit_loss
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
    return BacktestMetrics(
        total_setups=len(setups),
        validated_setups=sum(item.status == SetupStatus.VALIDATED for item in setups),
        rejected_setups=sum(item.status == SetupStatus.REJECTED for item in setups),
        expired_setups=sum(item.status == SetupStatus.EXPIRED for item in setups),
        simulated_trades=len(trades),
        winning_trades=len(winners),
        losing_trades=len(losers),
        win_rate_percent=(len(winners) / len(trades) * 100) if trades else None,
        net_profit_loss=net,
        maximum_drawdown=drawdown,
        average_risk_reward=(
            sum(trade.planned_risk_reward_ratio for trade in trades) / len(trades)
            if trades else None
        ),
        expectancy=net / len(trades) if trades else None,
        profit_factor=(gross_profit / gross_loss if gross_loss else None),
        average_trade_duration_minutes=(
            sum(trade.duration_minutes for trade in trades) / len(trades)
            if trades else None
        ),
    )


def group_metrics(
    setups: Sequence[BacktestSetup],
    trades: Sequence[BacktestTrade],
    initial_balance: float,
    field: str,
) -> dict[str, BacktestMetrics]:
    groups = sorted(
        {str(getattr(item, field).value) for item in setups}
        | {str(getattr(item, field).value) for item in trades}
    )
    output: dict[str, BacktestMetrics] = {}
    for key in groups:
        group_setups = [
            item for item in setups if getattr(item, field).value == key
        ]
        group_trades = [
            item for item in trades if getattr(item, field).value == key
        ]
        output[key] = calculate_metrics(group_setups, group_trades, initial_balance)
    return output


def normalize_utc(value: datetime, name: str) -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{name.capitalize()} must include a timezone")
    return value.astimezone(timezone.utc)
