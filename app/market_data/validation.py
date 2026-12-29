from datetime import datetime, timedelta
from typing import Iterable

from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.providers.fixture import timeframe_seconds


def validate_candle_sequence(
    candles: Iterable[OhlcCandle],
    timeframe: TimeFrame,
) -> list[OhlcCandle]:
    ordered = sorted(candles, key=lambda candle: candle.timestamp)
    if not ordered:
        return []

    symbol = ordered[0].symbol
    interval = timedelta(seconds=timeframe_seconds(timeframe))
    missing: list[str] = []
    duplicates = 0

    for previous, current in zip(ordered, ordered[1:]):
        if current.symbol != symbol:
            raise InvalidMarketDataError("Candles contain multiple symbols")
        if current.timeframe != timeframe:
            raise InvalidMarketDataError("Candles contain multiple timeframes")

        difference = current.timestamp - previous.timestamp
        if difference == timedelta(0):
            duplicates += 1
            continue
        if difference < interval:
            raise InvalidMarketDataError(
                "Candle timestamps are shorter than the configured timeframe"
            )

        gap_start = previous.timestamp + interval
        while gap_start < current.timestamp:
            missing.append(gap_start.isoformat())
            gap_start += interval

    if duplicates:
        raise InvalidMarketDataError("Duplicate candle timestamps are not allowed")
    if missing:
        raise InvalidMarketDataError(
            f"Missing {len(missing)} expected candle(s); first missing: {missing[0]}"
        )

    return ordered


def validate_not_stale(
    candles: Iterable[OhlcCandle],
    stale_after_seconds: int,
    reference_time: datetime,
) -> None:
    values = list(candles)
    if not values:
        raise InvalidMarketDataError("Cannot assess staleness for an empty candle sequence")

    latest = max(candle.timestamp for candle in values)
    age = reference_time - latest
    if age > timedelta(seconds=stale_after_seconds):
        raise InvalidMarketDataError(
            f"Latest candle is stale: age {age.total_seconds():.0f} seconds"
        )
