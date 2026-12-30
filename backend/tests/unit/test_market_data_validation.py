from datetime import datetime, timedelta, timezone

import pytest

from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.validation import validate_candle_sequence, validate_not_stale


def make_candle(timestamp: datetime) -> OhlcCandle:
    return OhlcCandle(
        symbol="EURUSD",
        timeframe=TimeFrame.M5,
        timestamp=timestamp,
        open=1.1000,
        high=1.1010,
        low=1.0990,
        close=1.1005,
        volume=100,
    )


def test_validate_candle_sequence_accepts_and_sorts_valid_candles() -> None:
    start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    candles = [
        make_candle(start + timedelta(minutes=10)),
        make_candle(start),
        make_candle(start + timedelta(minutes=5)),
    ]

    result = validate_candle_sequence(candles, TimeFrame.M5)

    assert [candle.timestamp for candle in result] == [
        start,
        start + timedelta(minutes=5),
        start + timedelta(minutes=10),
    ]


def test_validate_candle_sequence_rejects_missing_candle() -> None:
    start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    candles = [make_candle(start), make_candle(start + timedelta(minutes=10))]

    with pytest.raises(InvalidMarketDataError, match="Missing 1 expected candle"):
        validate_candle_sequence(candles, TimeFrame.M5)


def test_validate_candle_sequence_allows_normal_forex_weekend_closure() -> None:
    friday_close = datetime(2026, 1, 2, 21, 55, tzinfo=timezone.utc)
    sunday_open = datetime(2026, 1, 4, 22, 0, tzinfo=timezone.utc)

    result = validate_candle_sequence(
        [make_candle(friday_close), make_candle(sunday_open)],
        TimeFrame.M5,
    )

    assert result[0].timestamp == friday_close
    assert result[1].timestamp == sunday_open


def test_validate_candle_sequence_rejects_duplicates() -> None:
    start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)

    with pytest.raises(InvalidMarketDataError, match="Duplicate candle"):
        validate_candle_sequence([make_candle(start), make_candle(start)], TimeFrame.M5)


def test_validate_not_stale_accepts_recent_candle() -> None:
    latest = datetime(2026, 1, 1, 12, 4, tzinfo=timezone.utc)
    validate_not_stale(
        [make_candle(latest)],
        stale_after_seconds=300,
        reference_time=latest,
        timeframe=TimeFrame.M5,
    )


def test_validate_not_stale_rejects_old_candle() -> None:
    latest = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)

    with pytest.raises(InvalidMarketDataError, match="Latest candle is stale"):
        validate_not_stale(
            [make_candle(latest)],
            stale_after_seconds=300,
            reference_time=latest + timedelta(minutes=20),
            timeframe=TimeFrame.M5,
        )
