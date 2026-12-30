from collections.abc import Awaitable, Callable
from typing import TypeVar

from fastapi import APIRouter, Depends, HTTPException, Query

from app.analysis.dependencies import get_mt5_provider
from app.market_data.exceptions import InvalidMarketDataError, ProviderUnavailableError
from app.market_data.providers.metatrader5 import MetaTrader5Provider
from app.market_data.schemas.mt5 import (
    MT5AccountInfo,
    MT5HealthResponse,
    MT5SymbolAvailability,
    MT5SymbolInfo,
    MT5TerminalInfo,
)
from app.market_data.symbols import normalize_mt5_symbol

T = TypeVar("T")
router = APIRouter(prefix="/market-data/mt5", tags=["market-data"])


@router.get("/health", response_model=MT5HealthResponse)
async def mt5_health(
    provider: MetaTrader5Provider = Depends(get_mt5_provider),
) -> MT5HealthResponse:
    return await call_provider(provider.health_check)


@router.get("/terminal", response_model=MT5TerminalInfo)
async def terminal_info(
    provider: MetaTrader5Provider = Depends(get_mt5_provider),
) -> MT5TerminalInfo:
    return await call_provider(provider.get_terminal_info)


@router.get("/account", response_model=MT5AccountInfo)
async def account_info(
    provider: MetaTrader5Provider = Depends(get_mt5_provider),
) -> MT5AccountInfo:
    return await call_provider(provider.get_account_info)


@router.get("/symbols", response_model=list[MT5SymbolInfo])
async def available_symbols(
    limit: int = Query(default=500, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    provider: MetaTrader5Provider = Depends(get_mt5_provider),
) -> list[MT5SymbolInfo]:
    return await call_provider(
        lambda: provider.get_available_symbols(limit=limit, offset=offset)
    )


@router.get("/symbols/{symbol}/availability", response_model=MT5SymbolAvailability)
async def symbol_availability(
    symbol: str,
    provider: MetaTrader5Provider = Depends(get_mt5_provider),
) -> MT5SymbolAvailability:
    normalized_symbol = validate_path_symbol(symbol)
    return await call_provider(lambda: provider.check_symbol(normalized_symbol))


@router.post("/symbols/{symbol}/select", response_model=MT5SymbolAvailability)
async def select_symbol(
    symbol: str,
    provider: MetaTrader5Provider = Depends(get_mt5_provider),
) -> MT5SymbolAvailability:
    normalized_symbol = validate_path_symbol(symbol)
    return await call_provider(
        lambda: provider.check_symbol(normalized_symbol, select_if_needed=True)
    )


def validate_path_symbol(symbol: str) -> str:
    try:
        return normalize_mt5_symbol(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


async def call_provider(operation: Callable[[], Awaitable[T]]) -> T:
    try:
        return await operation()
    except ProviderUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except InvalidMarketDataError as exc:
        raise HTTPException(
            status_code=502,
            detail="MetaTrader 5 returned invalid market-data information.",
        ) from exc
