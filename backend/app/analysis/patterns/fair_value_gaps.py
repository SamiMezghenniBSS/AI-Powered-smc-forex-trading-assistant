from collections.abc import Sequence
from datetime import datetime

from app.analysis.smc_schemas import (
    DetectionStatus,
    FairValueGap,
    FairValueGapDetection,
    GapStatus,
    StructureDirection,
)
from app.analysis.validation import validate_analysis_input
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.symbols import normalize_mt5_symbol
from app.market_data.timeframes import timeframe_duration


def detect_fair_value_gaps(
    symbol: str,
    timeframe: TimeFrame,
    candles: Sequence[OhlcCandle],
    source: str,
    as_of: datetime,
    stale_after_seconds: int = 300,
) -> FairValueGapDetection:
    normalized_symbol = normalize_mt5_symbol(symbol)
    ordered, normalized_source, cutoff = validate_analysis_input(
        candles,
        timeframe,
        source,
        as_of,
        normalized_symbol,
        stale_after_seconds,
    )
    if len(ordered) < 3:
        return FairValueGapDetection(
            status=DetectionStatus.INSUFFICIENT_DATA,
            symbol=normalized_symbol,
            timeframe=timeframe,
            source=normalized_source,
            as_of=cutoff,
            gaps=[],
            reason="Three closed candles are required for an FVG.",
        )

    interval = timeframe_duration(timeframe)
    gaps: list[FairValueGap] = []
    for index in range(len(ordered) - 2):
        first, middle, third = ordered[index : index + 3]
        confirmation = third.timestamp + interval
        if confirmation > cutoff:
            continue

        direction: StructureDirection | None = None
        if first.high < third.low:
            direction = StructureDirection.BULLISH
            lower_bound, upper_bound = first.high, third.low
        elif first.low > third.high:
            direction = StructureDirection.BEARISH
            lower_bound, upper_bound = third.high, first.low
        else:
            continue

        status = GapStatus.ACTIVE
        status_timestamp: datetime | None = None
        later_candles = ordered[index + 3 :]
        for later in later_candles:
            if direction == StructureDirection.BULLISH:
                invalidated = later.close < lower_bound
                fully_filled = later.low <= lower_bound
                partially_filled = later.low < upper_bound
            else:
                invalidated = later.close > upper_bound
                fully_filled = later.high >= upper_bound
                partially_filled = later.high > lower_bound

            if invalidated:
                status = GapStatus.INVALIDATED
                status_timestamp = later.timestamp + interval
                break
            if fully_filled:
                status = GapStatus.FULLY_FILLED
                status_timestamp = later.timestamp + interval
            elif partially_filled and status == GapStatus.ACTIVE:
                status = GapStatus.PARTIALLY_FILLED
                status_timestamp = later.timestamp + interval

        gaps.append(
            FairValueGap(
                id=f"FVG:{direction.value}:{first.timestamp.isoformat()}",
                symbol=normalized_symbol,
                timeframe=timeframe,
                direction=direction,
                lower_bound=lower_bound,
                upper_bound=upper_bound,
                first_candle_timestamp=first.timestamp,
                middle_candle_timestamp=middle.timestamp,
                third_candle_timestamp=third.timestamp,
                created_at=confirmation,
                status=status,
                status_timestamp=status_timestamp,
                source=normalized_source,
                evidence=(
                    f"Three closed candles form a strict range non-overlap: "
                    f"first/third boundary prices are {lower_bound} and {upper_bound}."
                ),
            )
        )

    return FairValueGapDetection(
        status=DetectionStatus.CONFIRMED if gaps else DetectionStatus.NONE,
        symbol=normalized_symbol,
        timeframe=timeframe,
        source=normalized_source,
        as_of=cutoff,
        gaps=gaps,
        reason=None if gaps else "No strict three-candle range non-overlap was found.",
    )
