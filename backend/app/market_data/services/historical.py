from collections.abc import Callable
from datetime import datetime, timezone

from app.market_data.cache import InMemoryHistoricalCache
from app.market_data.exceptions import (
    InvalidMarketDataError,
    ProviderUnavailableError,
    StaleMarketDataError,
)
from app.market_data.interfaces.provider import MarketDataProvider
from app.market_data.models import (
    HistoricalDataResponse,
    MarketDataStatus,
    TimeFrame,
)
from app.market_data.symbols import normalize_mt5_symbol
from app.market_data.timeframes import timeframe_duration
from app.market_data.validation import validate_candle_sequence, validate_not_stale


class HistoricalMarketDataService:
    def __init__(
        self,
        provider: MarketDataProvider,
        cache_ttl_seconds: int = 60,
        stale_after_seconds: int = 300,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if stale_after_seconds < 0:
            raise ValueError("stale_after_seconds cannot be negative")
        self.provider = provider
        self.cache = InMemoryHistoricalCache(cache_ttl_seconds)
        self.stale_after_seconds = stale_after_seconds
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> HistoricalDataResponse:
        try:
            normalized_symbol = normalize_mt5_symbol(symbol)
        except ValueError as exc:
            return failed_response(
                MarketDataStatus.INVALID_REQUEST,
                symbol.strip().upper(),
                timeframe,
                self.provider.name,
                str(exc),
                normalize_datetime(self._clock()),
            )
        normalized_start = normalize_datetime(start)
        normalized_end = normalize_datetime(end)
        reference_time = normalize_datetime(self._clock())

        invalid_reason = validate_request(
            normalized_symbol,
            normalized_start,
            normalized_end,
            limit,
            reference_time,
        )
        if invalid_reason is not None:
            return failed_response(
                MarketDataStatus.INVALID_REQUEST,
                normalized_symbol,
                timeframe,
                self.provider.name,
                invalid_reason,
                reference_time,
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
                fetched = await self.provider.get_historical_ohlc(
                    normalized_symbol,
                    timeframe,
                    normalized_start,
                    normalized_end,
                    limit,
                )
            except ProviderUnavailableError as exc:
                return failed_response(
                    MarketDataStatus.PROVIDER_UNAVAILABLE,
                    normalized_symbol,
                    timeframe,
                    self.provider.name,
                    str(exc),
                    reference_time,
                )
            except InvalidMarketDataError as exc:
                return failed_response(
                    MarketDataStatus.DATA_INVALID,
                    normalized_symbol,
                    timeframe,
                    self.provider.name,
                    str(exc),
                    reference_time,
                )

            if not isinstance(fetched, (list, tuple)):
                return failed_response(
                    MarketDataStatus.DATA_INVALID,
                    normalized_symbol,
                    timeframe,
                    self.provider.name,
                    "Provider returned a malformed candle sequence",
                    reference_time,
                )
            try:
                validated = validate_candle_sequence(
                    fetched,
                    timeframe,
                    symbol=normalized_symbol,
                    start=normalized_start,
                    end=normalized_end,
                )
            except InvalidMarketDataError as exc:
                return failed_response(
                    MarketDataStatus.DATA_INVALID,
                    normalized_symbol,
                    timeframe,
                    self.provider.name,
                    str(exc),
                    reference_time,
                )

            candles = [
                candle
                for candle in validated
                if candle.timestamp + timeframe_duration(timeframe)
                <= min(normalized_end, reference_time)
            ]
            if limit is not None:
                candles = candles[-limit:]

        if not candles:
            return failed_response(
                MarketDataStatus.DATA_UNAVAILABLE,
                normalized_symbol,
                timeframe,
                self.provider.name,
                "Provider returned no closed candles for the requested range",
                reference_time,
            )

        try:
            candles = validate_candle_sequence(
                candles,
                timeframe,
                symbol=normalized_symbol,
                start=normalized_start,
                end=normalized_end,
            )
            validate_not_stale(
                candles,
                stale_after_seconds=self.stale_after_seconds,
                reference_time=reference_time,
                timeframe=timeframe,
            )
        except StaleMarketDataError as exc:
            return failed_response(
                MarketDataStatus.DATA_STALE,
                normalized_symbol,
                timeframe,
                self.provider.name,
                str(exc),
                reference_time,
            )
        except InvalidMarketDataError as exc:
            return failed_response(
                MarketDataStatus.DATA_INVALID,
                normalized_symbol,
                timeframe,
                self.provider.name,
                str(exc),
                reference_time,
            )

        if cached is None:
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
            retrieved_at=reference_time,
        )


def validate_request(
    symbol: str,
    start: datetime,
    end: datetime,
    limit: int | None,
    reference_time: datetime,
) -> str | None:
    try:
        normalize_mt5_symbol(symbol)
    except ValueError as exc:
        return str(exc)
    if limit is not None and limit <= 0:
        return "Limit must be greater than zero"
    if limit is not None and limit > 5000:
        return "Limit cannot exceed 5000 candles"
    if start >= end:
        return "Start time must be before end time"
    if end > reference_time:
        return "End time cannot be in the future"
    return None


def normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def failed_response(
    status: MarketDataStatus,
    symbol: str,
    timeframe: TimeFrame,
    provider: str,
    reason: str,
    retrieved_at: datetime,
) -> HistoricalDataResponse:
    return HistoricalDataResponse(
        status=status,
        symbol=symbol,
        timeframe=timeframe,
        candles=[],
        provider=provider,
        retrieved_at=retrieved_at,
        reason=reason,
    )
