from fastapi.testclient import TestClient

from app.analysis.dependencies import get_mt5_provider
from app.main import app
from app.market_data.exceptions import ProviderUnavailableError
from app.market_data.schemas.mt5 import (
    MT5AccountInfo,
    MT5HealthResponse,
    MT5SymbolAvailability,
    MT5SymbolInfo,
    MT5TerminalInfo,
)


class StubMT5Provider:
    async def health_check(self) -> MT5HealthResponse:
        return MT5HealthResponse(
            connected=True,
            terminal_name="MetaTrader 5",
            terminal_version="5.00",
            terminal_build=5000,
        )

    async def get_terminal_info(self) -> MT5TerminalInfo:
        return MT5TerminalInfo(
            connected=True,
            name="MetaTrader 5",
            company="MetaQuotes",
            version="5.00",
            build=5000,
        )

    async def get_account_info(self) -> MT5AccountInfo:
        return MT5AccountInfo(currency="USD", leverage=100, trade_mode="demo")

    async def get_available_symbols(
        self,
        limit: int = 500,
        offset: int = 0,
    ) -> list[MT5SymbolInfo]:
        return [
            MT5SymbolInfo(
                symbol="EURUSD.a",
                description="Broker suffix",
                visible=True,
                digits=5,
            )
        ]

    async def check_symbol(
        self,
        symbol: str,
        select_if_needed: bool = False,
    ) -> MT5SymbolAvailability:
        return MT5SymbolAvailability(
            symbol=symbol,
            available=True,
            selected=select_if_needed,
            selection_attempted=select_if_needed,
        )


def test_mt5_diagnostics_routes_return_validated_safe_data() -> None:
    app.dependency_overrides[get_mt5_provider] = lambda: StubMT5Provider()
    try:
        client = TestClient(app)
        health = client.get("/api/v1/market-data/mt5/health")
        account = client.get("/api/v1/market-data/mt5/account")
        symbols = client.get("/api/v1/market-data/mt5/symbols")
        selected = client.post(
            "/api/v1/market-data/mt5/symbols/EURUSD.a/select"
        )
    finally:
        app.dependency_overrides.clear()

    assert health.status_code == 200
    assert health.json()["connected"] is True
    assert account.json() == {
        "currency": "USD",
        "leverage": 100,
        "trade_mode": "demo",
    }
    assert "login" not in account.json()
    assert "password" not in account.json()
    assert symbols.json()[0]["symbol"] == "EURUSD.a"
    assert selected.json()["selected"] is True


def test_mt5_diagnostics_route_reports_terminal_unavailable() -> None:
    class UnavailableProvider(StubMT5Provider):
        async def health_check(self) -> MT5HealthResponse:
            raise ProviderUnavailableError("MT5 terminal unavailable")

    app.dependency_overrides[get_mt5_provider] = lambda: UnavailableProvider()
    try:
        response = TestClient(app).get("/api/v1/market-data/mt5/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json()["error"]["message"] == "MT5 terminal unavailable"


def test_mt5_symbol_route_rejects_invalid_symbol_before_provider_call() -> None:
    class NoCallProvider(StubMT5Provider):
        async def check_symbol(
            self,
            symbol: str,
            select_if_needed: bool = False,
        ) -> MT5SymbolAvailability:
            raise AssertionError("Invalid symbol must fail before provider access")

    app.dependency_overrides[get_mt5_provider] = lambda: NoCallProvider()
    try:
        response = TestClient(app).get(
            "/api/v1/market-data/mt5/symbols/EURUSD!/availability"
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
