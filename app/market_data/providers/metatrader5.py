from datetime import datetime, timezone
from importlib import import_module
from typing import Optional

from app.market_data.exceptions import ProviderUnavailableError
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.providers.base import MarketDataProvider


class MetaTrader5Provider(MarketDataProvider):
    @property
    def name(self) -> str:
        return "mt5"

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: Optional[int] = None,
    ) -> list[OhlcCandle]:
        try:
            mt5 = import_module("MetaTrader5")
        except ImportError as exc:
            raise ProviderUnavailableError(
                "MetaTrader5 package is not installed"
            ) from exc

        if not mt5.initialize():
            error = mt5.last_error()
            mt5.shutdown()
            raise ProviderUnavailableError(
                f"MetaTrader 5 terminal is unavailable: {error}"
            )

        try:
            mt5_timeframe = getattr(mt5, f"TIMEFRAME_{timeframe.value}")
            if limit is not None:
                rates = mt5.copy_rates_from(
                    symbol,
                    mt5_timeframe,
                    end.astimezone(timezone.utc),
                    limit,
                )
            else:
                rates = mt5.copy_rates_range(
                    symbol,
                    mt5_timeframe,
                    start.astimezone(timezone.utc),
                    end.astimezone(timezone.utc),
                )
        except (AttributeError, OSError) as exc:
            raise ProviderUnavailableError(
                f"MetaTrader 5 historical data request failed: {exc}"
            ) from exc
        finally:
            mt5.shutdown()

        if rates is None or len(rates) == 0:
            return []

        return [
            OhlcCandle(
                symbol=symbol,
                timeframe=timeframe,
                timestamp=datetime.fromtimestamp(rate["time"], tz=timezone.utc),
                open=float(rate["open"]),
                high=float(rate["high"]),
                low=float(rate["low"]),
                close=float(rate["close"]),
                volume=float(rate["tick_volume"]),
            )
            for rate in rates
        ]
