from datetime import datetime, timedelta, timezone
from asyncio import run

import pytest

from app.market_data.exceptions import (
    ProviderUnavailableError,
)
from app.market_data.models import MarketDataStatus, OhlcCandle, TimeFrame
from app.market_data.interfaces.provider import MarketDataProvider
from app.market_data.providers.factory import create_market_data_provider
from app.market_data.providers.metatrader5 import MetaTrader5Provider
from app.market_data.services.historical import HistoricalMarketDataService
from tests.fixtures.providers import DeterministicMarketDataProvider

NOW = datetime(2026, 1, 1, 12, 6, tzinfo=timezone.utc)


def candle(timestamp: datetime, timeframe: TimeFrame = TimeFrame.M5) -> OhlcCandle:
    return OhlcCandle(
        symbol="EURUSD",
        timeframe=timeframe,
        timestamp=timestamp,
        open=1.1000,
        high=1.1010,
        low=1.0990,
        close=1.1005,
        volume=100,
    )


class UnavailableProvider(MarketDataProvider):
    @property
    def name(self) -> str:
        return "offline"

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> list[OhlcCandle]:
        raise ProviderUnavailableError("terminal unavailable")


class InvalidProvider(MarketDataProvider):
    @property
    def name(self) -> str:
        return "invalid"

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> list[OhlcCandle]:
        return [candle(start).model_copy(update={"symbol": "GBPUSD"})]


def make_service(provider: MarketDataProvider) -> HistoricalMarketDataService:
    return HistoricalMarketDataService(
        provider,
        cache_ttl_seconds=0,
        stale_after_seconds=300,
        clock=lambda: NOW,
    )


def test_service_returns_only_closed_candles() -> None:
    start = NOW - timedelta(minutes=11)
    provider = DeterministicMarketDataProvider(
        [
            candle(start),
            candle(start + timedelta(minutes=5)),
            candle(start + timedelta(minutes=10)),
        ]
    )
    result = run(
        make_service(provider).get_historical_ohlc(
            "eurusd",
            TimeFrame.M5,
            start,
            NOW,
        )
    )

    assert result.status == MarketDataStatus.AVAILABLE
    assert result.symbol == "EURUSD"
    assert result.provider == "test-fixture"
    assert [item.timestamp for item in result.candles] == [
        start,
        start + timedelta(minutes=5),
    ]


def test_service_returns_explicit_provider_unavailable_status() -> None:
    start = NOW - timedelta(minutes=10)
    result = run(
        make_service(UnavailableProvider()).get_historical_ohlc(
            "EURUSD",
            TimeFrame.M5,
            start,
            NOW,
        )
    )

    assert result.status == MarketDataStatus.PROVIDER_UNAVAILABLE
    assert result.candles == []
    assert result.reason == "terminal unavailable"


def test_service_marks_wrong_symbol_as_invalid_data() -> None:
    start = NOW - timedelta(minutes=5)
    result = run(
        make_service(InvalidProvider()).get_historical_ohlc(
            "EURUSD",
            TimeFrame.M5,
            start,
            NOW,
        )
    )

    assert result.status == MarketDataStatus.DATA_INVALID
    assert "requested EURUSD" in result.reason


def test_service_rejects_future_and_invalid_requests() -> None:
    service = make_service(UnavailableProvider())
    start = NOW - timedelta(minutes=5)

    invalid_range = run(
        service.get_historical_ohlc("EURUSD", TimeFrame.M5, NOW, NOW)
    )
    future_range = run(
        service.get_historical_ohlc(
            "EURUSD",
            TimeFrame.M5,
            start,
            NOW + timedelta(minutes=1),
        )
    )
    invalid_symbol = run(
        service.get_historical_ohlc("EUR/USD", TimeFrame.M5, start, NOW)
    )

    assert invalid_range.status == MarketDataStatus.INVALID_REQUEST
    assert future_range.status == MarketDataStatus.INVALID_REQUEST
    assert invalid_symbol.status == MarketDataStatus.INVALID_REQUEST


def test_service_surfaces_stale_data() -> None:
    start = NOW - timedelta(hours=1)
    service = make_service(DeterministicMarketDataProvider([candle(start)]))

    result = run(
        service.get_historical_ohlc(
            "EURUSD",
            TimeFrame.M5,
            start,
            NOW,
        )
    )

    assert result.status == MarketDataStatus.DATA_STALE
    assert "stale" in result.reason.lower()


def test_provider_factory_only_creates_live_mt5_provider() -> None:
    assert isinstance(create_market_data_provider("mt5"), MetaTrader5Provider)
    with pytest.raises(ProviderUnavailableError):
        create_market_data_provider("fixture")
