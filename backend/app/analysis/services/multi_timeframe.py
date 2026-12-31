import asyncio
from collections.abc import Callable
from datetime import datetime, timezone

from app.analysis.multi_timeframe_schemas import (
    MultiTimeframeAnalysis,
    MultiTimeframeOverview,
    MultiTimeframeStatus,
    PotentialZone,
    TimeframeAnalysis,
    TimeframeConflict,
    TimeframeRole,
    ZoneType,
)
from app.analysis.smc_schemas import (
    DetectionStatus,
    GapStatus,
    OrderBlockStatus,
    SMCAnalysisResult,
    StructureBreak,
    StructureDirection,
    SwingType,
)
from app.analysis.services.smc_engine import SMCAnalysisEngine, insufficient_analysis
from app.analysis.services.pipeline import HistoricalMarketData
from app.core.multi_timeframe_config import MultiTimeframeConfig
from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.models import HistoricalDataResponse, MarketDataStatus, TimeFrame
from app.market_data.symbols import normalize_mt5_symbol
from app.market_data.timeframes import timeframe_duration


class MultiTimeframeAnalysisService:
    def __init__(
        self,
        market_data: HistoricalMarketData,
        smc_engine: SMCAnalysisEngine,
        config: MultiTimeframeConfig,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.market_data = market_data
        self.smc_engine = smc_engine
        self.config = config
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    async def analyze(
        self,
        symbol: str,
        as_of: datetime | None = None,
        config: MultiTimeframeConfig | None = None,
    ) -> MultiTimeframeAnalysis:
        effective_config = config or self.config
        normalized_symbol = normalize_mt5_symbol(symbol)
        now = normalize_aware_utc(self._clock(), "current time")
        cutoff = normalize_aware_utc(as_of, "as_of") if as_of is not None else now
        if cutoff > now:
            raise InvalidMarketDataError("Multi-timeframe cutoff cannot be in the future")

        requests = [
            self._fetch_timeframe(normalized_symbol, timeframe, cutoff, effective_config)
            for timeframe in effective_config.requested_timeframes
        ]
        responses = await asyncio.gather(*requests)
        layers = [
            self._analyze_timeframe(
                normalized_symbol,
                result,
                cutoff,
                effective_config,
            )
            for result in responses
        ]
        overview = build_overview(
            normalized_symbol,
            cutoff,
            layers,
            effective_config,
        )
        return MultiTimeframeAnalysis(
            symbol=normalized_symbol,
            as_of=cutoff,
            status=overview.status,
            timeframes=layers,
            overview=overview,
        )

    async def _fetch_timeframe(
        self,
        symbol: str,
        timeframe: TimeFrame,
        end: datetime,
        config: MultiTimeframeConfig,
    ) -> HistoricalDataResponse:
        interval = timeframe_duration(timeframe)
        start = end - interval * (config.history_candles * 3)
        return await self.market_data.get_historical_ohlc(
            symbol=symbol,
            timeframe=timeframe,
            start=start,
            end=end,
            limit=config.history_candles,
        )

    def _analyze_timeframe(
        self,
        symbol: str,
        response: HistoricalDataResponse,
        cutoff: datetime,
        config: MultiTimeframeConfig,
    ) -> TimeframeAnalysis:
        role = timeframe_role(response.timeframe, config)
        required = role != TimeframeRole.CONFIRMATION
        source = response.provider
        candles = response.candles
        latest_closed = (
            max(candle.timestamp for candle in candles)
            + timeframe_duration(response.timeframe)
            if candles and response.status == MarketDataStatus.AVAILABLE
            else None
        )
        latest_closed_candle = (
            max(candles, key=lambda candle: candle.timestamp)
            if candles and response.status == MarketDataStatus.AVAILABLE
            else None
        )

        if response.status != MarketDataStatus.AVAILABLE:
            result = insufficient_analysis(
                symbol,
                response.timeframe,
                source,
                cutoff,
                response.reason or f"Market data status is {response.status.value}.",
                self.smc_engine.config,
            )
            return TimeframeAnalysis(
                timeframe=response.timeframe,
                role=role,
                required=required,
                data_status=response.status,
                analysis_status=DetectionStatus.INSUFFICIENT_DATA,
                source=source,
                candle_count=len(candles),
                latest_closed_timestamp=latest_closed,
                latest_closed_candle=latest_closed_candle,
                smc=result,
                reason=response.reason,
            )

        if len(candles) < config.minimum_candles:
            reason = (
                f"Received {len(candles)} closed candles; "
                f"{config.minimum_candles} are required."
            )
            result = insufficient_analysis(
                symbol,
                response.timeframe,
                source,
                cutoff,
                reason,
                self.smc_engine.config,
            )
            return TimeframeAnalysis(
                timeframe=response.timeframe,
                role=role,
                required=required,
                data_status=response.status,
                analysis_status=DetectionStatus.INSUFFICIENT_DATA,
                source=source,
                candle_count=len(candles),
                latest_closed_timestamp=latest_closed,
                latest_closed_candle=latest_closed_candle,
                smc=result,
                reason=reason,
            )

        result = self.smc_engine.analyze(
            symbol,
            response.timeframe,
            candles,
            source,
            cutoff,
        )
        return TimeframeAnalysis(
            timeframe=response.timeframe,
            role=role,
            required=required,
            data_status=response.status,
            analysis_status=result.status,
            source=source,
            candle_count=len(candles),
            latest_closed_timestamp=latest_closed,
            latest_closed_candle=latest_closed_candle,
            direction=structure_direction(result),
            smc=result,
            reason=result.reason,
        )


def normalize_aware_utc(value: datetime, name: str) -> datetime:
    if value.tzinfo is None:
        raise InvalidMarketDataError(f"{name.capitalize()} must include a timezone")
    return value.astimezone(timezone.utc)


def timeframe_role(
    timeframe: TimeFrame,
    config: MultiTimeframeConfig,
) -> TimeframeRole:
    roles = {
        config.higher_timeframe: TimeframeRole.HIGHER,
        config.intermediate_timeframe: TimeframeRole.INTERMEDIATE,
        config.areas_timeframe: TimeframeRole.AREAS,
        config.confirmation_timeframe: TimeframeRole.CONFIRMATION,
    }
    return roles[timeframe]


def structure_direction(result: SMCAnalysisResult) -> StructureDirection | None:
    if result.structure_breaks.events:
        latest = max(
            result.structure_breaks.events,
            key=lambda event: event.confirmation_timestamp,
        )
        return latest.direction
    return result.structure_breaks.initial_direction


def build_overview(
    symbol: str,
    as_of: datetime,
    layers: list[TimeframeAnalysis],
    config: MultiTimeframeConfig,
) -> MultiTimeframeOverview:
    by_timeframe = {layer.timeframe: layer for layer in layers}
    higher = by_timeframe.get(config.higher_timeframe)
    intermediate = by_timeframe.get(config.intermediate_timeframe)
    areas = by_timeframe.get(config.areas_timeframe)

    higher_direction = higher.direction if higher else None
    required_layers = (higher, intermediate, areas)
    required_data_ready = all(
        layer is not None
        and layer.data_status == MarketDataStatus.AVAILABLE
        and layer.candle_count >= config.minimum_candles
        for layer in required_layers
    )
    if (
        not required_data_ready
        or higher_direction not in {
            StructureDirection.BULLISH,
            StructureDirection.BEARISH,
        }
        or intermediate is None
        or intermediate.direction not in {
            StructureDirection.BULLISH,
            StructureDirection.BEARISH,
        }
    ):
        status = MultiTimeframeStatus.INSUFFICIENT_DATA
        reason = "Required H4/H1/M15 market evidence or directional structure is insufficient."
    elif intermediate.direction != higher_direction:
        status = MultiTimeframeStatus.MIXED_STRUCTURE
        reason = "H4 and H1 directional structures conflict."
    elif higher_direction == StructureDirection.BULLISH:
        status = MultiTimeframeStatus.BULLISH_ALIGNMENT
        reason = None
    else:
        status = MultiTimeframeStatus.BEARISH_ALIGNMENT
        reason = None

    latest_bos: list[StructureBreak] = []
    latest_choch: list[StructureBreak] = []
    swing_levels = []
    active_order_blocks = []
    active_fvgs = []
    support: list[PotentialZone] = []
    resistance: list[PotentialZone] = []
    conflicts: list[TimeframeConflict] = []
    evidence: list[str] = []

    for layer in layers:
        result = layer.smc
        if result is None:
            continue
        if result.structure_breaks.events:
            bos_events = [
                event
                for event in result.structure_breaks.events
                if event.type.value == "BOS"
            ]
            choch_events = [
                event
                for event in result.structure_breaks.events
                if event.type.value == "CHOCH"
            ]
            if bos_events:
                latest_bos.append(max(bos_events, key=lambda item: item.confirmation_timestamp))
            if choch_events:
                latest_choch.append(
                    max(choch_events, key=lambda item: item.confirmation_timestamp)
                )

        for swing_type in (SwingType.HIGH, SwingType.LOW):
            candidates = [
                swing for swing in result.swings.swings if swing.type == swing_type
            ]
            if candidates:
                latest_swing = max(candidates, key=lambda item: item.confirmation_timestamp)
                swing_levels.append(latest_swing)
                support_or_resistance = (
                    support if swing_type == SwingType.LOW else resistance
                )
                support_or_resistance.append(
                    PotentialZone(
                        id=f"SWING:{latest_swing.id}",
                        type=ZoneType.SWING_LEVEL,
                        role="SUPPORT" if swing_type == SwingType.LOW else "RESISTANCE",
                        timeframe=layer.timeframe,
                        lower_bound=latest_swing.price,
                        upper_bound=latest_swing.price,
                        timestamp=latest_swing.confirmation_timestamp,
                        source=latest_swing.source,
                        evidence=latest_swing.evidence,
                    )
                )

        for block in result.order_blocks.candidates:
            if block.status != OrderBlockStatus.ACTIVE:
                continue
            active_order_blocks.append(block)
            target = support if block.direction == StructureDirection.BULLISH else resistance
            target.append(
                PotentialZone(
                    id=block.id,
                    type=ZoneType.ORDER_BLOCK,
                    role="SUPPORT" if target is support else "RESISTANCE",
                    timeframe=layer.timeframe,
                    lower_bound=block.lower_bound,
                    upper_bound=block.upper_bound,
                    timestamp=block.created_at,
                    source=block.source,
                    evidence=block.evidence,
                )
            )

        for gap in result.fair_value_gaps.gaps:
            if gap.status != GapStatus.ACTIVE:
                continue
            active_fvgs.append(gap)
            target = support if gap.direction == StructureDirection.BULLISH else resistance
            target.append(
                PotentialZone(
                    id=gap.id,
                    type=ZoneType.FAIR_VALUE_GAP,
                    role="SUPPORT" if target is support else "RESISTANCE",
                    timeframe=layer.timeframe,
                    lower_bound=gap.lower_bound,
                    upper_bound=gap.upper_bound,
                    timestamp=gap.created_at,
                    source=gap.source,
                    evidence=gap.evidence,
                )
            )

        if (
            higher_direction in {
                StructureDirection.BULLISH,
                StructureDirection.BEARISH,
            }
            and layer.timeframe != config.higher_timeframe
            and layer.direction in {
                StructureDirection.BULLISH,
                StructureDirection.BEARISH,
            }
            and layer.direction != higher_direction
        ):
            conflicts.append(
                TimeframeConflict(
                    timeframe=layer.timeframe,
                    role=layer.role,
                    higher_timeframe_direction=higher_direction,
                    timeframe_direction=layer.direction,
                    as_of=layer.latest_closed_timestamp or as_of,
                    evidence=(
                        f"{layer.timeframe.value} structure is {layer.direction.value} "
                        f"while {config.higher_timeframe.value} context is "
                        f"{higher_direction.value}; lower-timeframe evidence is retained "
                        "and does not overwrite the higher timeframe."
                    ),
                )
            )
        elif layer.direction is not None:
            evidence.append(
                f"{layer.timeframe.value} ({layer.role.value}) structure: "
                f"{layer.direction.value}; latest closed candle "
                f"{layer.latest_closed_timestamp.isoformat() if layer.latest_closed_timestamp else 'unavailable'}."
            )

    latest_bos.sort(key=lambda item: item.timeframe.value)
    latest_choch.sort(key=lambda item: item.timeframe.value)
    swing_levels.sort(key=lambda item: (item.timeframe.value, item.type.value))
    active_order_blocks.sort(key=lambda item: (item.timeframe.value, item.created_at))
    active_fvgs.sort(key=lambda item: (item.timeframe.value, item.created_at))
    support.sort(key=lambda item: (item.timeframe.value, item.lower_bound, item.id))
    resistance.sort(key=lambda item: (item.timeframe.value, item.lower_bound, item.id))
    conflicts.sort(key=lambda item: item.timeframe.value)

    if not evidence:
        evidence.append(reason or "Insufficient independent timeframe evidence.")

    return MultiTimeframeOverview(
        symbol=symbol,
        as_of=as_of,
        status=status,
        higher_timeframe=config.higher_timeframe,
        higher_timeframe_direction=higher_direction,
        latest_bos=latest_bos,
        latest_choch=latest_choch,
        relevant_swing_levels=swing_levels,
        active_order_blocks=active_order_blocks,
        active_fair_value_gaps=active_fvgs,
        potential_support=support,
        potential_resistance=resistance,
        conflicts=conflicts,
        evidence=evidence,
        reason=reason,
    )
