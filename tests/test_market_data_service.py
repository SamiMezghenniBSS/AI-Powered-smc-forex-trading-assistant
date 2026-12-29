from datetime import datetime, timedelta, timezone
from asyncio import run

from app.market_data.exceptions import ProviderUnavailableError
from app.market_data.models import MarketDataStatus, TimeFrame
from app.market_data.providers.base import MarketDataProvider
from app.market_data.providers.fixture import FixtureMarketDataProvider
from app.market_data.providers.factory import create_market_data_provider
from app.market_data.providers.metatrader5 import MetaTrader5Provider
from app.market_data.service import HistoricalMarketDataService


class UnavailableProvider(MarketDataProvider):
    @property
    def name(self) -> str:
        return "unavailable"

    async def get_historical_ohlc(
        self,
        symbol,
        timeframe,
        start,
        end,
        limit=None,
    ):
        raise ProviderUnavailableError("provider offline")


def test_fixture_provider_returns_historical_candles() -> None:
    service = HistoricalMarketDataService(FixtureMarketDataProvider(), cache_ttl_seconds=0)
    start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=10)

    result = run(
        service.get_historical_ohlc(
            "eurusd",
            TimeFrame.M5,
            start,
            end,
        )
    )

    assert result.status == MarketDataStatus.AVAILABLE
    assert result.symbol == "EURUSD"
    assert result.provider == "fixture"
    assert len(result.candles) == 3
    assert result.candles[0].timestamp.tzinfo == timezone.utc


def test_service_returns_explicit_unavailable_status() -> None:
    service = HistoricalMarketDataService(UnavailableProvider())
    start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)

    result = run(
        service.get_historical_ohlc(
            "EURUSD",
            TimeFrame.M5,
            start,
            start + timedelta(minutes=5),
        )
    )

    assert result.status == MarketDataStatus.DATA_UNAVAILABLE
    assert result.candles == []
    assert result.reason == "provider offline"


def test_service_rejects_invalid_request() -> None:
    service = HistoricalMarketDataService(FixtureMarketDataProvider())
    timestamp = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)

    result = run(
        service.get_historical_ohlc(
            "EURUSD",
            TimeFrame.M5,
            timestamp,
            timestamp,
        )
    )

    assert result.status == MarketDataStatus.DATA_UNAVAILABLE
    assert result.reason == "Start time must be before end time"


def test_provider_factory_creates_supported_providers() -> None:
    assert create_market_data_provider("fixture").name == "fixture"
    assert isinstance(create_market_data_provider("mt5"), MetaTrader5Provider)
