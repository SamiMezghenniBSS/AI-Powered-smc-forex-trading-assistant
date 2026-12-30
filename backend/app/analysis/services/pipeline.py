from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from typing import Protocol

from app.analysis.schemas import AnalysisStatus, PairAnalysisResponse
from app.market_data.models import (
    HistoricalDataResponse,
    MarketDataStatus,
    TimeFrame,
)
from app.market_data.symbols import normalize_mt5_symbol


class HistoricalMarketData(Protocol):
    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> HistoricalDataResponse: ...


class MarketAnalysisPipeline:
    """Collect validated closed-candle evidence without interpreting patterns."""

    def __init__(
        self,
        market_data: HistoricalMarketData,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.market_data = market_data
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    async def analyze_pair(
        self,
        symbol: str,
        timeframes: Sequence[TimeFrame],
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> PairAnalysisResponse:
        results = [
            await self.market_data.get_historical_ohlc(
                symbol=symbol,
                timeframe=timeframe,
                start=start,
                end=end,
                limit=limit,
            )
            for timeframe in timeframes
        ]
        requested_at = self._clock()
        if requested_at.tzinfo is None:
            requested_at = requested_at.replace(tzinfo=timezone.utc)
        else:
            requested_at = requested_at.astimezone(timezone.utc)
        status = (
            AnalysisStatus.COMPLETE
            if results
            and all(result.status == MarketDataStatus.AVAILABLE for result in results)
            else AnalysisStatus.INCOMPLETE
        )
        return PairAnalysisResponse(
            symbol=normalize_mt5_symbol(symbol),
            status=status,
            requested_at=requested_at,
            timeframes=results,
        )
