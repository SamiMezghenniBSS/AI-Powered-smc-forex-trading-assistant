import asyncio
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from importlib import import_module
import sys
from typing import Any, Protocol, TypeVar

from pydantic import ValidationError

from app.market_data.exceptions import InvalidMarketDataError, ProviderUnavailableError
from app.market_data.interfaces.provider import MarketDataProvider
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.schemas.broker import BrokerRiskInputs
from app.market_data.schemas.mt5 import (
    MT5AccountInfo,
    MT5HealthResponse,
    MT5SymbolAvailability,
    MT5SymbolInfo,
    MT5TerminalInfo,
)
from app.market_data.symbols import normalize_mt5_symbol
from app.market_data.timeframes import timeframe_duration

T = TypeVar("T")


class _RateRecord(Protocol):
    def __getitem__(self, key: str, /) -> int | float: ...


class MetaTrader5Provider(MarketDataProvider):
    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    @property
    def name(self) -> str:
        return "mt5"

    async def health_check(self) -> MT5HealthResponse:
        return await asyncio.to_thread(
            self._with_terminal,
            self._read_health,
        )

    async def get_terminal_info(self) -> MT5TerminalInfo:
        return await asyncio.to_thread(
            self._with_terminal,
            self._read_terminal_info,
        )

    async def get_account_info(self) -> MT5AccountInfo:
        return await asyncio.to_thread(
            self._with_terminal,
            self._read_account_info,
        )

    async def get_risk_inputs(self, symbol: str) -> BrokerRiskInputs:
        try:
            normalized_symbol = normalize_mt5_symbol(symbol)
        except ValueError as exc:
            raise InvalidMarketDataError(str(exc)) from exc
        return await asyncio.to_thread(
            self._with_terminal,
            lambda mt5: self._read_risk_inputs(mt5, normalized_symbol),
        )

    async def get_available_symbols(
        self,
        limit: int = 500,
        offset: int = 0,
    ) -> list[MT5SymbolInfo]:
        if limit < 1 or limit > 5000:
            raise InvalidMarketDataError("Symbol limit must be between 1 and 5000")
        if offset < 0:
            raise InvalidMarketDataError("Symbol offset cannot be negative")
        return await asyncio.to_thread(
            self._with_terminal,
            lambda mt5: self._read_symbols(mt5, limit, offset),
        )

    async def check_symbol(
        self,
        symbol: str,
        select_if_needed: bool = False,
    ) -> MT5SymbolAvailability:
        try:
            normalized_symbol = normalize_mt5_symbol(symbol)
        except ValueError as exc:
            raise InvalidMarketDataError(str(exc)) from exc
        return await asyncio.to_thread(
            self._with_terminal,
            lambda mt5: self._read_symbol_availability(
                mt5,
                normalized_symbol,
                select_if_needed,
            ),
        )

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> list[OhlcCandle]:
        try:
            normalized_symbol = normalize_mt5_symbol(symbol)
        except ValueError as exc:
            raise InvalidMarketDataError(str(exc)) from exc
        normalized_start = normalize_aware_datetime(start, "start")
        normalized_end = normalize_aware_datetime(end, "end")
        reference_time = normalize_aware_datetime(self._clock(), "current time")
        if normalized_start >= normalized_end:
            raise InvalidMarketDataError("Start time must be before end time")
        if normalized_end > reference_time:
            raise InvalidMarketDataError("End time cannot be in the future")
        if limit is not None and (limit <= 0 or limit > 5000):
            raise InvalidMarketDataError("Limit must be between 1 and 5000 candles")

        return await asyncio.to_thread(
            self._with_terminal,
            lambda mt5: self._read_rates(
                mt5,
                normalized_symbol,
                timeframe,
                normalized_start,
                normalized_end,
                limit,
            ),
        )

    def _with_terminal(self, operation: Callable[[Any], T]) -> T:
        if sys.platform != "win32":
            raise ProviderUnavailableError(
                "MetaTrader 5 data access is supported only on native Windows"
            )
        try:
            mt5: Any = import_module("MetaTrader5")
        except (ImportError, OSError) as exc:
            raise ProviderUnavailableError(
                "MetaTrader5 package is not installed or could not be loaded"
            ) from exc

        try:
            initialized = mt5.initialize()
        except (AttributeError, OSError, RuntimeError) as exc:
            raise ProviderUnavailableError(
                "MetaTrader 5 initialization failed"
            ) from exc
        if not initialized:
            raise ProviderUnavailableError(
                f"MetaTrader 5 terminal is unavailable "
                f"(error code {self._last_error_code(mt5)})"
            )

        try:
            return operation(mt5)
        except (AttributeError, OSError, RuntimeError) as exc:
            raise ProviderUnavailableError(
                "MetaTrader 5 request failed"
            ) from exc
        finally:
            mt5.shutdown()

    def _read_health(self, mt5: Any) -> MT5HealthResponse:
        terminal = self._read_terminal_info(mt5)
        if not terminal.connected:
            raise ProviderUnavailableError(
                "MetaTrader 5 terminal is initialized but not connected"
            )
        return MT5HealthResponse(
            connected=True,
            terminal_name=terminal.name,
            terminal_version=terminal.version,
            terminal_build=terminal.build,
        )

    @staticmethod
    def _read_terminal_info(mt5: Any) -> MT5TerminalInfo:
        raw_info = mt5.terminal_info()
        if raw_info is None:
            raise ProviderUnavailableError(
                "MetaTrader 5 did not return terminal information"
            )
        try:
            return MT5TerminalInfo(
                connected=raw_info.connected,
                name=raw_info.name,
                company=raw_info.company,
                version=str(raw_info.version),
                build=raw_info.build,
            )
        except (AttributeError, TypeError, ValueError, ValidationError) as exc:
            raise InvalidMarketDataError(
                "MetaTrader 5 returned invalid terminal information"
            ) from exc

    @staticmethod
    def _read_account_info(mt5: Any) -> MT5AccountInfo:
        raw_info = mt5.account_info()
        if raw_info is None:
            raise ProviderUnavailableError(
                "MetaTrader 5 did not return account information"
            )
        trade_mode_constants = {
            getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", 0): "demo",
            getattr(mt5, "ACCOUNT_TRADE_MODE_CONTEST", 1): "contest",
            getattr(mt5, "ACCOUNT_TRADE_MODE_REAL", 2): "real",
        }
        try:
            return MT5AccountInfo(
                currency=raw_info.currency,
                leverage=raw_info.leverage,
                trade_mode=trade_mode_constants.get(raw_info.trade_mode, "unknown"),
            )
        except (AttributeError, TypeError, ValueError, ValidationError) as exc:
            raise InvalidMarketDataError(
                "MetaTrader 5 returned invalid account information"
            ) from exc

    def _read_risk_inputs(self, mt5: Any, symbol: str) -> BrokerRiskInputs:
        raw_account = mt5.account_info()
        if raw_account is None:
            raise ProviderUnavailableError(
                "MetaTrader 5 did not return account information"
            )
        raw_symbol = mt5.symbol_info(symbol)
        if raw_symbol is None:
            raise InvalidMarketDataError(
                f"MetaTrader 5 has no symbol specifications for {symbol}"
            )
        captured_at = normalize_aware_datetime(self._clock(), "current time")
        try:
            return BrokerRiskInputs(
                balance=raw_account.balance,
                account_currency=raw_account.currency,
                contract_size=raw_symbol.trade_contract_size,
                tick_size=raw_symbol.trade_tick_size,
                tick_value_per_lot=raw_symbol.trade_tick_value,
                volume_step=raw_symbol.volume_step,
                minimum_volume=raw_symbol.volume_min,
                maximum_volume=raw_symbol.volume_max,
                captured_at=captured_at,
                source="mt5",
            )
        except (AttributeError, TypeError, ValueError, ValidationError) as exc:
            raise InvalidMarketDataError(
                "MetaTrader 5 returned invalid account or symbol risk inputs"
            ) from exc

    def _read_symbols(
        self,
        mt5: Any,
        limit: int,
        offset: int,
    ) -> list[MT5SymbolInfo]:
        raw_symbols = mt5.symbols_get()
        if raw_symbols is None:
            raise ProviderUnavailableError(
                "MetaTrader 5 could not retrieve the available symbols "
                f"(error code {self._last_error_code(mt5)})"
            )
        try:
            symbols = [
                MT5SymbolInfo(
                    symbol=item.name,
                    description=item.description or "",
                    visible=item.visible,
                    digits=item.digits,
                    currency_base=item.currency_base or "",
                    currency_profit=item.currency_profit or "",
                )
                for item in raw_symbols
            ]
        except (AttributeError, TypeError, ValueError, ValidationError) as exc:
            raise InvalidMarketDataError(
                "MetaTrader 5 returned invalid symbol information"
            ) from exc
        return symbols[offset : offset + limit]

    def _read_symbol_availability(
        self,
        mt5: Any,
        symbol: str,
        select_if_needed: bool,
    ) -> MT5SymbolAvailability:
        raw_info = mt5.symbol_info(symbol)
        if raw_info is None:
            return MT5SymbolAvailability(
                symbol=symbol,
                available=False,
                selected=False,
                reason="Symbol is not available in the terminal",
            )

        try:
            selected = bool(raw_info.visible)
        except AttributeError as exc:
            raise InvalidMarketDataError(
                "MetaTrader 5 returned invalid symbol visibility information"
            ) from exc
        selection_attempted = False
        if not selected and select_if_needed:
            selection_attempted = True
            if not mt5.symbol_select(symbol, True):
                return MT5SymbolAvailability(
                    symbol=symbol,
                    available=True,
                    selected=False,
                    selection_attempted=True,
                    reason="Terminal could not select the symbol",
                )
            refreshed_info = mt5.symbol_info(symbol)
            try:
                selected = bool(refreshed_info and refreshed_info.visible)
            except AttributeError as exc:
                raise InvalidMarketDataError(
                    "MetaTrader 5 returned invalid symbol visibility information"
                ) from exc

        return MT5SymbolAvailability(
            symbol=symbol,
            available=True,
            selected=selected,
            selection_attempted=selection_attempted,
            reason=(
                "Symbol is available but not selected"
                if not selected
                else None
            ),
        )

    def _read_rates(
        self,
        mt5: Any,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None,
    ) -> list[OhlcCandle]:
        if mt5.symbol_info(symbol) is None:
            raise InvalidMarketDataError(
                f"MetaTrader 5 does not provide symbol {symbol}"
            )
        reference_time = normalize_aware_datetime(self._clock(), "current time")
        rates = self._request_rates(
            mt5,
            symbol,
            timeframe,
            start,
            end,
            limit,
            reference_time,
        )
        if rates is None:
            raise ProviderUnavailableError(
                "MetaTrader 5 historical request returned no result "
                f"(error code {self._last_error_code(mt5)})"
            )
        candles = self._to_candles(rates, symbol, timeframe)
        interval = timeframe_duration(timeframe)
        closed_before = min(end, reference_time)
        closed = [
            candle
            for candle in candles
            if start <= candle.timestamp
            and candle.timestamp + interval <= closed_before
        ]
        closed.sort(key=lambda candle: candle.timestamp)
        return closed[-limit:] if limit is not None else closed

    @staticmethod
    def _request_rates(
        mt5: Any,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None,
        reference_time: datetime,
    ) -> Iterable[_RateRecord] | None:
        try:
            mt5_timeframe = getattr(mt5, f"TIMEFRAME_{timeframe.value}")
            if limit is not None and end >= (
                reference_time - timeframe_duration(timeframe)
            ):
                return mt5.copy_rates_from_pos(
                    symbol,
                    mt5_timeframe,
                    1,
                    limit + 1,
                )
            if limit is not None:
                return mt5.copy_rates_from(
                    symbol,
                    mt5_timeframe,
                    end,
                    limit + 1,
                )
            return mt5.copy_rates_range(
                symbol,
                mt5_timeframe,
                start,
                end,
            )
        except AttributeError as exc:
            raise ProviderUnavailableError(
                f"MetaTrader 5 does not support timeframe {timeframe.value}"
            ) from exc

    @staticmethod
    def _to_candles(
        rates: Iterable[_RateRecord],
        symbol: str,
        timeframe: TimeFrame,
    ) -> list[OhlcCandle]:
        try:
            candles: list[OhlcCandle] = []
            for rate in rates:
                raw_timestamp = rate["time"]
                timestamp_seconds = int(raw_timestamp)
                if (
                    isinstance(raw_timestamp, bool)
                    or timestamp_seconds != raw_timestamp
                ):
                    raise ValueError("Rate timestamp must be an integer Unix timestamp")
                candles.append(
                    OhlcCandle(
                        symbol=symbol,
                        timeframe=timeframe,
                        timestamp=datetime.fromtimestamp(
                            timestamp_seconds,
                            tz=timezone.utc,
                        ),
                        open=float(rate["open"]),
                        high=float(rate["high"]),
                        low=float(rate["low"]),
                        close=float(rate["close"]),
                        volume=float(rate["tick_volume"]),
                    )
                )
            return candles
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise InvalidMarketDataError(
                "MetaTrader 5 returned a malformed OHLC rate"
            ) from exc

    @staticmethod
    def _last_error_code(mt5: Any) -> str:
        try:
            error = mt5.last_error()
        except (AttributeError, OSError, RuntimeError):
            return "unknown"
        if isinstance(error, (tuple, list)) and error:
            return str(error[0])
        return "unknown"


def normalize_aware_datetime(value: datetime, name: str) -> datetime:
    if value.tzinfo is None:
        raise InvalidMarketDataError(f"{name.capitalize()} time must include a timezone")
    return value.astimezone(timezone.utc)
