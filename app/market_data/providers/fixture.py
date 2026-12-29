from datetime import datetime, timedelta, timezone
from typing import Optional

from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.providers.base import MarketDataProvider


class FixtureMarketDataProvider(MarketDataProvider):
    """Deterministic provider for tests and local development; never used for live prices."""

    @property
    def name(self) -> str:
        return "fixture"

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: Optional[int] = None,
    ) -> list[OhlcCandle]:
        interval = timeframe_seconds(timeframe)
        candles: list[OhlcCandle] = []
        timestamp = start.astimezone(timezone.utc)
        end = end.astimezone(timezone.utc)
        index = 0

        while timestamp <= end:
            if limit is not None and len(candles) >= limit:
                break
            price = 1.1000 + index * 0.0001
            candles.append(
                OhlcCandle(
                    symbol=symbol,
                    timeframe=timeframe,
                    timestamp=timestamp,
                    open=price,
                    high=price + 0.0002,
                    low=price - 0.0002,
                    close=price + 0.0001,
                    volume=100.0,
                )
            )
            timestamp += timedelta(seconds=interval)
            index += 1

        return candles


def timeframe_seconds(timeframe: TimeFrame) -> int:
    return {
        TimeFrame.M5: 300,
        TimeFrame.M15: 900,
        TimeFrame.M30: 1800,
        TimeFrame.H1: 3600,
        TimeFrame.H4: 14400,
        TimeFrame.D1: 86400,
    }[timeframe]
