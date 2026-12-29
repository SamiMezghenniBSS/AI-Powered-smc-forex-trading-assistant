from app.market_data.exceptions import ProviderUnavailableError
from app.market_data.providers.base import MarketDataProvider
from app.market_data.providers.fixture import FixtureMarketDataProvider
from app.market_data.providers.metatrader5 import MetaTrader5Provider


def create_market_data_provider(provider_name: str) -> MarketDataProvider:
    normalized_name = provider_name.strip().lower()
    if normalized_name == "fixture":
        return FixtureMarketDataProvider()
    if normalized_name == "mt5":
        return MetaTrader5Provider()
    raise ProviderUnavailableError(
        f"Unknown market data provider: {provider_name}"
    )
