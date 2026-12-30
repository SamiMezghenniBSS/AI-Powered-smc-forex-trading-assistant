from datetime import datetime, timezone
from typing import Iterable

from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.symbols import normalize_mt5_symbol
from app.market_data.timeframes import timeframe_duration
from app.market_data.validation import validate_candle_sequence, validate_not_stale


def validate_analysis_input(
    candles: Iterable[OhlcCandle],
    timeframe: TimeFrame,
    source: str,
    as_of: datetime,
    symbol: str | None = None,
    stale_after_seconds: int = 300,
) -> tuple[list[OhlcCandle], str, datetime]:
    if not source.strip():
        raise InvalidMarketDataError("Market-data source must be provided")
    if as_of.tzinfo is None:
        raise InvalidMarketDataError("SMC analysis cutoff must be timezone-aware")
    cutoff = as_of.astimezone(timezone.utc)
    normalized_symbol = normalize_mt5_symbol(symbol) if symbol is not None else None
    ordered = validate_candle_sequence(
        candles,
        timeframe,
        symbol=normalized_symbol,
    )
    if normalized_symbol is not None and any(
        candle.symbol != normalized_symbol for candle in ordered
    ):
        raise InvalidMarketDataError("SMC candles do not match the requested symbol")
    if any(candle.timestamp + timeframe_duration(timeframe) > cutoff for candle in ordered):
        raise InvalidMarketDataError(
            "SMC analysis requires candles that are closed at the analysis cutoff"
        )
    if any(candle.timestamp > cutoff for candle in ordered):
        raise InvalidMarketDataError("SMC input contains a future candle")
    if ordered:
        validate_not_stale(
            ordered,
            stale_after_seconds,
            cutoff,
            timeframe,
        )
    return ordered, source.strip(), cutoff
