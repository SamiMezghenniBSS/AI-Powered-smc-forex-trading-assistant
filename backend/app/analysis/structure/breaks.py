from collections.abc import Sequence
from datetime import datetime, timedelta

from app.analysis.smc_schemas import (
    BreakType,
    DetectionStatus,
    StructureBreak,
    StructureBreakDetection,
    StructureDirection,
    SwingPoint,
    SwingType,
)
from app.analysis.validation import validate_analysis_input
from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.timeframes import timeframe_duration
from app.market_data.symbols import normalize_mt5_symbol


def detect_structure_breaks(
    symbol: str,
    timeframe: TimeFrame,
    candles: Sequence[OhlcCandle],
    swings: Sequence[SwingPoint],
    source: str,
    as_of: datetime,
    stale_after_seconds: int = 300,
) -> StructureBreakDetection:
    normalized_symbol = normalize_mt5_symbol(symbol)
    ordered, normalized_source, cutoff = validate_analysis_input(
        candles,
        timeframe,
        source,
        as_of,
        normalized_symbol,
        stale_after_seconds,
    )
    if len({swing.id for swing in swings}) != len(swings):
        raise InvalidMarketDataError("Duplicate swing evidence is not allowed")
    for swing in swings:
        if (
            swing.symbol != normalized_symbol
            or swing.timeframe != timeframe
            or swing.source != normalized_source
        ):
            raise InvalidMarketDataError("Structure breaks require matching swing evidence")
        pivot_index = next(
            (
                index
                for index, candle in enumerate(ordered)
                if candle.timestamp == swing.timestamp
            ),
            None,
        )
        if pivot_index is None:
            raise InvalidMarketDataError(
                "Swing pivot must belong to the supplied candle sequence"
            )
        if pivot_index < swing.left_bars:
            raise InvalidMarketDataError("Swing left-side confirmation candles are missing")
        confirmation_index = pivot_index + swing.right_bars
        if confirmation_index >= len(ordered):
            raise InvalidMarketDataError(
                "Swing right-side confirmation candles are missing"
            )
        pivot = ordered[pivot_index]
        neighbors = (
            ordered[pivot_index - swing.left_bars : pivot_index]
            + ordered[pivot_index + 1 : confirmation_index + 1]
        )
        expected_price = pivot.high if swing.type == SwingType.HIGH else pivot.low
        strict_pivot = (
            all(expected_price > item.high for item in neighbors)
            if swing.type == SwingType.HIGH
            else all(expected_price < item.low for item in neighbors)
        )
        if (
            swing.price != expected_price
            or not strict_pivot
            or swing.confirmation_timestamp
            != ordered[confirmation_index].timestamp + timeframe_duration(timeframe)
        ):
            raise InvalidMarketDataError(
                "Swing evidence does not match the confirmed candle sequence"
            )

    if len(ordered) < 2 or len(swings) < 4:
        return StructureBreakDetection(
            status=DetectionStatus.INSUFFICIENT_DATA,
            symbol=normalized_symbol,
            timeframe=timeframe,
            source=normalized_source,
            as_of=cutoff,
            events=[],
            reason="More closed candles and confirmed swings are required.",
        )

    interval = timeframe_duration(timeframe)
    direction: StructureDirection | None = None
    initial_direction: StructureDirection | None = None
    consumed_levels: set[str] = set()
    events: list[StructureBreak] = []

    for index in range(1, len(ordered)):
        candle = ordered[index]
        available = [
            swing
            for swing in swings
            if swing.confirmation_timestamp <= candle.timestamp
            and swing.timestamp < candle.timestamp
        ]
        if direction is None:
            direction = infer_structure_direction(available)
            if direction is not None:
                initial_direction = direction
        if direction is None:
            continue

        previous_close = ordered[index - 1].close
        reference_type = (
            SwingType.HIGH if direction == StructureDirection.BULLISH else SwingType.LOW
        )
        protected_type = (
            SwingType.LOW if direction == StructureDirection.BULLISH else SwingType.HIGH
        )
        reference = latest_swing(available, reference_type)
        protected = latest_swing(available, protected_type)
        event: StructureBreak | None = None

        if direction == StructureDirection.BULLISH:
            if (
                protected is not None
                and protected.id not in consumed_levels
                and previous_close >= protected.price
                and candle.close < protected.price
            ):
                event = make_event(
                    normalized_symbol,
                    timeframe,
                    BreakType.CHOCH,
                    StructureDirection.BEARISH,
                    direction,
                    protected,
                    candle,
                    interval,
                    normalized_source,
                )
            elif (
                reference is not None
                and reference.id not in consumed_levels
                and previous_close <= reference.price
                and candle.close > reference.price
            ):
                event = make_event(
                    normalized_symbol,
                    timeframe,
                    BreakType.BOS,
                    direction,
                    direction,
                    reference,
                    candle,
                    interval,
                    normalized_source,
                )
        else:
            if (
                protected is not None
                and protected.id not in consumed_levels
                and previous_close <= protected.price
                and candle.close > protected.price
            ):
                event = make_event(
                    normalized_symbol,
                    timeframe,
                    BreakType.CHOCH,
                    StructureDirection.BULLISH,
                    direction,
                    protected,
                    candle,
                    interval,
                    normalized_source,
                )
            elif (
                reference is not None
                and reference.id not in consumed_levels
                and previous_close >= reference.price
                and candle.close < reference.price
            ):
                event = make_event(
                    normalized_symbol,
                    timeframe,
                    BreakType.BOS,
                    direction,
                    direction,
                    reference,
                    candle,
                    interval,
                    normalized_source,
                )

        if event is not None:
            consumed_levels.add(event.reference_swing.id)
            events.append(event)
            if event.type == BreakType.CHOCH:
                direction = event.direction

    if events:
        status = DetectionStatus.CONFIRMED
        reason = None
    elif initial_direction is None:
        status = DetectionStatus.UNCONFIRMED
        reason = "No aligned higher-high/higher-low or lower-low/lower-high structure."
    else:
        status = DetectionStatus.NONE
        reason = "No closed candle crossed an available structural level."
    return StructureBreakDetection(
        status=status,
        symbol=normalized_symbol,
        timeframe=timeframe,
        source=normalized_source,
        as_of=cutoff,
        initial_direction=initial_direction,
        events=events,
        reason=reason,
    )


def infer_structure_direction(
    swings: Sequence[SwingPoint],
) -> StructureDirection | None:
    highs = sorted(
        (swing for swing in swings if swing.type == SwingType.HIGH),
        key=lambda swing: swing.timestamp,
    )
    lows = sorted(
        (swing for swing in swings if swing.type == SwingType.LOW),
        key=lambda swing: swing.timestamp,
    )
    if len(highs) < 2 or len(lows) < 2:
        return None
    higher_highs = highs[-1].price > highs[-2].price
    higher_lows = lows[-1].price > lows[-2].price
    lower_highs = highs[-1].price < highs[-2].price
    lower_lows = lows[-1].price < lows[-2].price
    if higher_highs and higher_lows:
        return StructureDirection.BULLISH
    if lower_highs and lower_lows:
        return StructureDirection.BEARISH
    return None


def latest_swing(
    swings: Sequence[SwingPoint],
    swing_type: SwingType,
) -> SwingPoint | None:
    matching = [swing for swing in swings if swing.type == swing_type]
    return max(matching, key=lambda swing: swing.timestamp, default=None)


def make_event(
    symbol: str,
    timeframe: TimeFrame,
    break_type: BreakType,
    direction: StructureDirection,
    previous_direction: StructureDirection,
    reference: SwingPoint,
    candle: OhlcCandle,
    interval: timedelta,
    source: str,
) -> StructureBreak:
    confirmation = candle.timestamp + interval
    return StructureBreak(
        id=f"{break_type.value}:{direction.value}:{candle.timestamp.isoformat()}:{reference.id}",
        symbol=symbol,
        timeframe=timeframe,
        type=break_type,
        direction=direction,
        previous_direction=previous_direction,
        reference_swing=reference,
        candle_timestamp=candle.timestamp,
        confirmation_timestamp=confirmation,
        close=candle.close,
        source=source,
        evidence=(
            f"Closed candle close {candle.close} crossed strictly beyond "
            f"{reference.type.value.lower()} level {reference.price}; "
            "wick-only and repeated closes are not counted."
        ),
    )
