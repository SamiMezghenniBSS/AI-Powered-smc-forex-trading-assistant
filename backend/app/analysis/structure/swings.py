from collections.abc import Sequence
from datetime import datetime

from app.analysis.smc_schemas import (
    DetectionStatus,
    SwingConfig,
    SwingDetection,
    SwingPoint,
    SwingType,
)
from app.analysis.validation import validate_analysis_input
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.timeframes import timeframe_duration
from app.market_data.symbols import normalize_mt5_symbol


def detect_swings(
    symbol: str,
    timeframe: TimeFrame,
    candles: Sequence[OhlcCandle],
    source: str,
    as_of: datetime,
    config: SwingConfig | None = None,
    stale_after_seconds: int = 300,
) -> SwingDetection:
    settings = config or SwingConfig()
    normalized_symbol = normalize_mt5_symbol(symbol)
    ordered, normalized_source, cutoff = validate_analysis_input(
        candles,
        timeframe,
        source,
        as_of,
        normalized_symbol,
        stale_after_seconds,
    )
    minimum_history = settings.left_bars + settings.right_bars + 1
    if len(ordered) < minimum_history:
        return SwingDetection(
            status=DetectionStatus.INSUFFICIENT_DATA,
            symbol=normalized_symbol,
            timeframe=timeframe,
            source=normalized_source,
            as_of=cutoff,
            config=settings,
            swings=[],
            reason=f"At least {minimum_history} closed candles are required.",
        )

    interval = timeframe_duration(timeframe)
    swings: list[SwingPoint] = []
    for index in range(settings.left_bars, len(ordered) - settings.right_bars):
        candle = ordered[index]
        left = ordered[index - settings.left_bars : index]
        right = ordered[index + 1 : index + settings.right_bars + 1]

        if all(candle.high > neighbor.high for neighbor in (*left, *right)):
            swings.append(
                SwingPoint(
                    id=f"HIGH:{candle.timestamp.isoformat()}",
                    symbol=normalized_symbol,
                    timeframe=timeframe,
                    type=SwingType.HIGH,
                    price=candle.high,
                    timestamp=candle.timestamp,
                    confirmation_timestamp=right[-1].timestamp + interval,
                    source=normalized_source,
                    left_bars=settings.left_bars,
                    right_bars=settings.right_bars,
                    evidence=(
                        f"High {candle.high} is strictly greater than the highs "
                        f"of {settings.left_bars} left and {settings.right_bars} "
                        "right candles."
                    ),
                )
            )
        if all(candle.low < neighbor.low for neighbor in (*left, *right)):
            swings.append(
                SwingPoint(
                    id=f"LOW:{candle.timestamp.isoformat()}",
                    symbol=normalized_symbol,
                    timeframe=timeframe,
                    type=SwingType.LOW,
                    price=candle.low,
                    timestamp=candle.timestamp,
                    confirmation_timestamp=right[-1].timestamp + interval,
                    source=normalized_source,
                    left_bars=settings.left_bars,
                    right_bars=settings.right_bars,
                    evidence=(
                        f"Low {candle.low} is strictly less than the lows "
                        f"of {settings.left_bars} left and {settings.right_bars} "
                        "right candles."
                    ),
                )
            )

    swings.sort(key=lambda swing: (swing.timestamp, swing.type.value))
    return SwingDetection(
        status=DetectionStatus.CONFIRMED if swings else DetectionStatus.NONE,
        symbol=normalized_symbol,
        timeframe=timeframe,
        source=normalized_source,
        as_of=cutoff,
        config=settings,
        swings=swings,
        reason=None if swings else "No strict swing pivots were confirmed.",
    )
