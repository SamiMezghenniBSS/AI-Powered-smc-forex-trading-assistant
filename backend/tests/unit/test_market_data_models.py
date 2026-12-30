from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.market_data.models import OhlcCandle, TimeFrame


def test_candle_normalizes_naive_timestamp_to_utc() -> None:
    candle = OhlcCandle(
        symbol="EURUSD",
        timeframe=TimeFrame.M5,
        timestamp=datetime(2026, 1, 1, 12, 0),
        open=1.1000,
        high=1.1010,
        low=1.0990,
        close=1.1005,
    )

    assert candle.timestamp.tzinfo == timezone.utc


def test_candle_rejects_invalid_ohlc_relationship() -> None:
    with pytest.raises(ValidationError):
        OhlcCandle(
            symbol="EURUSD",
            timeframe=TimeFrame.M5,
            timestamp=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
            open=1.1000,
            high=1.0990,
            low=1.0980,
            close=1.0995,
        )


def test_candle_rejects_non_positive_or_non_finite_price() -> None:
    with pytest.raises(ValidationError):
        OhlcCandle(
            symbol="EURUSD",
            timeframe=TimeFrame.M5,
            timestamp=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
            open=0,
            high=1.001,
            low=1.000,
            close=1.0005,
        )
