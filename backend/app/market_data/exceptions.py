class MarketDataError(Exception):
    """Base exception for market data failures."""


class ProviderUnavailableError(MarketDataError):
    """Raised when a market data provider cannot be reached or configured."""


class InvalidMarketDataError(MarketDataError):
    """Raised when provider data fails structural validation."""


class StaleMarketDataError(InvalidMarketDataError):
    """Raised when the latest closed candle exceeds the allowed staleness."""
