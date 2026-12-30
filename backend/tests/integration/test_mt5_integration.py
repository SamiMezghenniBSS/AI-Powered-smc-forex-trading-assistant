from datetime import datetime, timedelta, timezone
import os
import sys
from asyncio import run

import pytest

from app.market_data.exceptions import ProviderUnavailableError
from app.market_data.models import TimeFrame
from app.market_data.providers.metatrader5 import MetaTrader5Provider
from app.market_data.symbols import normalize_mt5_symbol
from app.market_data.timeframes import timeframe_duration


def test_live_mt5_health_and_closed_history() -> None:
    if os.getenv("RUN_MT5_INTEGRATION") != "1":
        pytest.skip("Set RUN_MT5_INTEGRATION=1 to use the installed MT5 terminal")
    if sys.platform != "win32":
        pytest.skip("MT5 integration tests run only on native Windows")
    pytest.importorskip("MetaTrader5")

    provider = MetaTrader5Provider()
    try:
        health = run(provider.health_check())
    except ProviderUnavailableError as exc:
        pytest.skip(f"MetaTrader 5 terminal is unavailable: {exc}")
    assert health.connected

    symbol = os.getenv("MT5_TEST_SYMBOL", "EURUSD")
    availability = run(provider.check_symbol(symbol))
    if not availability.available:
        pytest.skip(f"Test symbol {symbol} is not available in this terminal")

    now = datetime.now(timezone.utc)
    candles = run(
        provider.get_historical_ohlc(
            symbol=symbol,
            timeframe=TimeFrame.M5,
            start=now - timedelta(days=7),
            end=now,
            limit=5,
        )
    )
    if not candles:
        pytest.skip("The terminal returned no recent M5 candles")

    assert all(candle.symbol == normalize_mt5_symbol(symbol) for candle in candles)
    assert all(candle.timeframe == TimeFrame.M5 for candle in candles)
    assert all(
        candle.timestamp + timeframe_duration(TimeFrame.M5) <= now
        for candle in candles
    )
