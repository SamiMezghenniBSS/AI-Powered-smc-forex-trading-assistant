from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

from app.market_data.models import OhlcCandle, TimeFrame


class MarketDataProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Stable provider name used in response provenance."""

    @abstractmethod
    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: Optional[int] = None,
    ) -> list[OhlcCandle]:
        """Retrieve historical OHLC candles from the provider."""
