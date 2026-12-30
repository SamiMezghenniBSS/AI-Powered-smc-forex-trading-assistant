from datetime import datetime, timedelta, timezone
from typing import Iterable

from app.market_data.exceptions import InvalidMarketDataError, StaleMarketDataError
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.symbols import normalize_mt5_symbol
from app.market_data.timeframes import timeframe_duration


def validate_candle_sequence(
    candles: Iterable[OhlcCandle],
    timeframe: TimeFrame,
    symbol: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[OhlcCandle]:
    values = list(candles)
    if any(not isinstance(candle, OhlcCandle) for candle in values):
        raise InvalidMarketDataError("Provider returned a malformed candle")
    ordered = sorted(values, key=lambda candle: candle.timestamp)
    if not ordered:
        return []

    expected_symbol = (
        normalize_mt5_symbol(symbol) if symbol is not None else ordered[0].symbol
    )
    interval = timeframe_duration(timeframe)
    missing_count = 0
    first_missing: str | None = None
    previous_timestamp: datetime | None = None

    for current in ordered:
        if current.symbol != expected_symbol:
            raise InvalidMarketDataError(
                f"Provider returned {current.symbol} for requested {expected_symbol}"
            )
        if current.timeframe != timeframe:
            raise InvalidMarketDataError("Candles contain multiple timeframes")

        if start is not None and current.timestamp < start:
            raise InvalidMarketDataError("Provider returned a candle before the requested range")
        if end is not None and current.timestamp > end:
            raise InvalidMarketDataError("Provider returned a candle after the requested range")

        if previous_timestamp is not None:
            difference = current.timestamp - previous_timestamp
            if difference == timedelta(0):
                raise InvalidMarketDataError("Duplicate candle timestamps are not allowed")
            if difference < interval or difference % interval:
                raise InvalidMarketDataError(
                    "Candle timestamps do not match the configured timeframe"
                )

            if not is_normal_weekend_closure(
                previous_timestamp,
                current.timestamp,
                interval,
            ):
                gap_count = difference // interval - 1
                if gap_count:
                    missing_count += gap_count
                    if first_missing is None:
                        first_missing = (previous_timestamp + interval).isoformat()
        previous_timestamp = current.timestamp

    if missing_count:
        raise InvalidMarketDataError(
            f"Missing {missing_count} expected candle(s); "
            f"first missing: {first_missing}"
        )

    return ordered


def validate_not_stale(
    candles: Iterable[OhlcCandle],
    stale_after_seconds: int,
    reference_time: datetime,
    timeframe: TimeFrame,
) -> None:
    values = list(candles)
    if not values:
        raise InvalidMarketDataError("Cannot assess staleness for an empty candle sequence")

    latest = max(candle.timestamp for candle in values)
    if reference_time.tzinfo is None:
        raise ValueError("Staleness reference time must be timezone-aware")
    close_time = latest + timeframe_duration(timeframe)
    age = reference_time.astimezone(timezone.utc) - close_time
    tolerated_age = timeframe_duration(timeframe) + timedelta(
        seconds=stale_after_seconds
    )
    if age > tolerated_age:
        raise StaleMarketDataError(
            f"Latest candle is stale: age {age.total_seconds():.0f} seconds"
        )


def is_normal_weekend_closure(
    previous: datetime,
    current: datetime,
    interval: timedelta,
) -> bool:
    gap = current - previous
    crosses_weekend = previous.weekday() == 4 and current.weekday() in {6, 0}
    return crosses_weekend and gap <= interval + timedelta(days=3)
