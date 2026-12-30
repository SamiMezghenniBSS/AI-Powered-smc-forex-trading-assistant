from collections.abc import Sequence
from datetime import datetime

from app.analysis.smc_schemas import (
    BreakType,
    DetectionStatus,
    OrderBlockCandidate,
    OrderBlockConfig,
    OrderBlockDetection,
    OrderBlockStatus,
    StructureBreak,
    StructureDirection,
    ZoneBoundary,
)
from app.analysis.validation import validate_analysis_input
from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.symbols import normalize_mt5_symbol
from app.market_data.timeframes import timeframe_duration


def detect_order_blocks(
    symbol: str,
    timeframe: TimeFrame,
    candles: Sequence[OhlcCandle],
    breaks: Sequence[StructureBreak],
    source: str,
    as_of: datetime,
    config: OrderBlockConfig | None = None,
    stale_after_seconds: int = 300,
) -> OrderBlockDetection:
    settings = config or OrderBlockConfig()
    normalized_symbol = normalize_mt5_symbol(symbol)
    ordered, normalized_source, cutoff = validate_analysis_input(
        candles,
        timeframe,
        source,
        as_of,
        normalized_symbol,
        stale_after_seconds,
    )
    index_by_timestamp = {
        candle.timestamp: index for index, candle in enumerate(ordered)
    }
    candidates: list[OrderBlockCandidate] = []
    interval = timeframe_duration(timeframe)

    for event in breaks:
        if event.symbol != normalized_symbol or event.timeframe != timeframe:
            raise InvalidMarketDataError("Order-block breaks must match the candle identity")
        if event.source != normalized_source:
            raise InvalidMarketDataError("Order-block breaks must use the candle source")
        break_index = index_by_timestamp.get(event.candle_timestamp)
        if break_index is None:
            raise InvalidMarketDataError(
                "Order-block break candle must belong to the supplied sequence"
            )
        break_candle = ordered[break_index]
        if (
            event.confirmation_timestamp
            != break_candle.timestamp + interval
            or event.close != break_candle.close
        ):
            raise InvalidMarketDataError(
                "Order-block break evidence does not match its candle"
            )
        if event.type != BreakType.BOS:
            continue

        wanted_bearish = event.direction == StructureDirection.BULLISH
        first_candidate = max(0, break_index - settings.search_window)
        candidate_index: int | None = None
        for index in range(break_index - 1, first_candidate - 1, -1):
            candle = ordered[index]
            bearish = candle.close < candle.open
            bullish = candle.close > candle.open
            if (wanted_bearish and bearish) or (not wanted_bearish and bullish):
                candidate_index = index
                break
        if candidate_index is None:
            continue

        candidate = ordered[candidate_index]
        if settings.zone_boundary == ZoneBoundary.FULL_RANGE:
            lower_bound, upper_bound = candidate.low, candidate.high
        else:
            lower_bound = min(candidate.open, candidate.close)
            upper_bound = max(candidate.open, candidate.close)

        status = OrderBlockStatus.ACTIVE
        status_timestamp: datetime | None = None
        for later in ordered[break_index + 1 :]:
            if later.timestamp < event.confirmation_timestamp:
                continue
            if event.direction == StructureDirection.BULLISH:
                invalidated = later.close < lower_bound
            else:
                invalidated = later.close > upper_bound
            if invalidated:
                status = OrderBlockStatus.INVALIDATED
                status_timestamp = later.timestamp + interval
                break
            if (
                status == OrderBlockStatus.ACTIVE
                and later.high >= lower_bound
                and later.low <= upper_bound
            ):
                status = OrderBlockStatus.MITIGATED
                status_timestamp = later.timestamp + interval

        candidates.append(
            OrderBlockCandidate(
                id=f"OB:{event.id}:{candidate.timestamp.isoformat()}",
                symbol=normalized_symbol,
                timeframe=timeframe,
                direction=event.direction,
                lower_bound=lower_bound,
                upper_bound=upper_bound,
                candidate_timestamp=candidate.timestamp,
                created_at=event.confirmation_timestamp,
                status=status,
                status_timestamp=status_timestamp,
                linked_break_id=event.id,
                source=normalized_source,
                zone_boundary=settings.zone_boundary,
                evidence=(
                    f"Last opposite-direction closed candle within "
                    f"{settings.search_window} bars before confirmed {event.direction.value} "
                    f"BOS; zone uses {settings.zone_boundary.value.lower()} boundaries."
                ),
            )
        )

    return OrderBlockDetection(
        status=DetectionStatus.CONFIRMED if candidates else DetectionStatus.NONE,
        symbol=normalized_symbol,
        timeframe=timeframe,
        source=normalized_source,
        as_of=cutoff,
        config=settings,
        candidates=candidates,
        reason=None if candidates else "No BOS-linked opposite-candle candidate qualified.",
    )
