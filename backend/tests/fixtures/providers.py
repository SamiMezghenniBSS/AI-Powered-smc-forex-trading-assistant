from datetime import datetime

from app.market_data.interfaces.provider import MarketDataProvider
from app.market_data.models import OhlcCandle, TimeFrame


class DeterministicMarketDataProvider(MarketDataProvider):
    def __init__(self, candles: list[OhlcCandle]) -> None:
        self._candles = candles
        self.calls: list[tuple[str, TimeFrame, datetime, datetime, int | None]] = []

    @property
    def name(self) -> str:
        return "test-fixture"

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> list[OhlcCandle]:
        self.calls.append((symbol, timeframe, start, end, limit))
        candles = [
            candle
            for candle in self._candles
            if candle.symbol == symbol
            and candle.timeframe == timeframe
            and start <= candle.timestamp <= end
        ]
        return candles[-limit:] if limit is not None else candles
