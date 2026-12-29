from datetime import datetime, timezone
from typing import Optional

from app.market_data.cache import InMemoryHistoricalCache
from app.market_data.exceptions import (
    InvalidMarketDataError,
    MarketDataError,
)
from app.market_data.models import (
    HistoricalDataResponse,
    MarketDataStatus,
    OhlcCandle,
    TimeFrame,
)
from app.market_data.providers.base import MarketDataProvider
from app.market_data.validation import validate_candle_sequence


class HistoricalMarketDataService:
    def __init__(
        self,
        provider: MarketDataProvider,
        cache_ttl_seconds: int = 60,
    ) -> None:
        self.provider = provider
        self.cache = InMemoryHistoricalCache(cache_ttl_seconds)

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: Optional[int] = None,
    ) -> HistoricalDataResponse:
        normalized_symbol = symbol.strip().upper()
        normalized_start = normalize_datetime(start)
        normalized_end = normalize_datetime(end)

        if not normalized_symbol:
            return unavailable(
                symbol=normalized_symbol,
                timeframe=timeframe,
                provider=self.provider.name,
                reason="Symbol is required",
            )
        if limit is not None and limit <= 0:
            return unavailable(
                symbol=normalized_symbol,
                timeframe=timeframe,
                provider=self.provider.name,
                reason="Limit must be greater than zero",
            )
        if normalized_start >= normalized_end:
            return unavailable(
                symbol=normalized_symbol,
                timeframe=timeframe,
                provider=self.provider.name,
                reason="Start time must be before end time",
            )

        cached = self.cache.get(
            self.provider.name,
            normalized_symbol,
            timeframe,
            normalized_start,
            normalized_end,
            limit,
        )
        if cached is not None:
            candles = cached
        else:
            try:
                candles = await self.provider.get_historical_ohlc(
                    normalized_symbol,
                    timeframe,
                    normalized_start,
                    normalized_end,
                    limit,
                )
                candles = validate_candle_sequence(candles, timeframe)
            except MarketDataError as exc:
                return unavailable(
                    symbol=normalized_symbol,
                    timeframe=timeframe,
                    provider=self.provider.name,
                    reason=str(exc),
                )
            except Exception as exc:
                return unavailable(
                    symbol=normalized_symbol,
                    timeframe=timeframe,
                    provider=self.provider.name,
                    reason=f"Unexpected provider failure: {type(exc).__name__}",
                )

            if not candles:
                return unavailable(
                    symbol=normalized_symbol,
                    timeframe=timeframe,
                    provider=self.provider.name,
                    reason="Provider returned no candles",
                )

            self.cache.set(
                self.provider.name,
                normalized_symbol,
                timeframe,
                normalized_start,
                normalized_end,
                limit,
                candles,
            )

        return HistoricalDataResponse(
            status=MarketDataStatus.AVAILABLE,
            symbol=normalized_symbol,
            timeframe=timeframe,
            candles=candles,
            provider=self.provider.name,
            retrieved_at=datetime.now(timezone.utc),
        )


def normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def unavailable(
    symbol: str,
    timeframe: TimeFrame,
    provider: str,
    reason: str,
) -> HistoricalDataResponse:
    return HistoricalDataResponse(
        status=MarketDataStatus.DATA_UNAVAILABLE,
        symbol=symbol,
        timeframe=timeframe,
        candles=[],
        provider=provider,
        retrieved_at=datetime.now(timezone.utc),
        reason=reason,
    )
