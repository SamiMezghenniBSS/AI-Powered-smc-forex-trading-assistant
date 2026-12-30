from datetime import datetime, timedelta, timezone
from asyncio import run

from fastapi.testclient import TestClient

from app.analysis.dependencies import get_analysis_pipeline, get_scanner_service
from app.analysis.schemas import (
    AnalysisStatus,
)
from app.analysis.services.pipeline import MarketAnalysisPipeline
from app.core.project_config import WatchlistConfig
from app.main import app
from app.market_data.models import HistoricalDataResponse, MarketDataStatus, TimeFrame
from app.market_data.models import OhlcCandle
from app.scanner.service import ScannerService

NOW = datetime(2026, 1, 1, 12, 6, tzinfo=timezone.utc)


class RecordingMarketData:
    def __init__(self) -> None:
        self.calls: list[tuple[str, TimeFrame]] = []

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None,
    ) -> HistoricalDataResponse:
        self.calls.append((symbol, timeframe))
        return HistoricalDataResponse(
            status=MarketDataStatus.PROVIDER_UNAVAILABLE,
            symbol=symbol,
            timeframe=timeframe,
            candles=[],
            provider="test",
            retrieved_at=NOW,
            reason="test fixture has no candles",
        )


def test_manual_pair_and_scanner_use_the_shared_analysis_pipeline() -> None:
    market_data = RecordingMarketData()
    pipeline = MarketAnalysisPipeline(market_data, clock=lambda: NOW)
    config = WatchlistConfig.model_validate(
        {
            "watchlist": ["EURUSD", "GBPUSD"],
            "timeframes": ["M5"],
            "scanner": {"enabled": True},
        }
    )
    scanner = ScannerService(pipeline, config, clock=lambda: NOW)
    manual = run(
        pipeline.analyze_pair(
            "USDJPY",
            [TimeFrame.M5],
            NOW - timedelta(hours=1),
            NOW,
        )
    )
    scan = run(scanner.scan_once(limit_per_timeframe=10))

    assert manual.status == AnalysisStatus.INCOMPLETE
    assert scan.status == AnalysisStatus.INCOMPLETE
    assert manual.smc_analysis[0].status.value == "INSUFFICIENT_DATA"
    assert market_data.calls == [
        ("USDJPY", TimeFrame.M5),
        ("EURUSD", TimeFrame.M5),
        ("GBPUSD", TimeFrame.M5),
    ]


def test_manual_analysis_api_uses_injected_pipeline() -> None:
    market_data = RecordingMarketData()
    pipeline = MarketAnalysisPipeline(market_data, clock=lambda: NOW)
    app.dependency_overrides[get_analysis_pipeline] = lambda: pipeline
    try:
        response = TestClient(app).post(
            "/api/v1/analysis/pair",
            json={
                "symbol": "eurusd",
                "start": (NOW - timedelta(hours=1)).isoformat(),
                "end": NOW.isoformat(),
                "timeframes": ["M5"],
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "INCOMPLETE"
    assert response.json()["timeframes"][0]["status"] == "PROVIDER_UNAVAILABLE"
    assert market_data.calls == [("EURUSD", TimeFrame.M5)]


def test_pipeline_adds_deterministic_smc_evidence_for_available_candles() -> None:
    class AvailableMarketData:
        async def get_historical_ohlc(
            self,
            symbol: str,
            timeframe: TimeFrame,
            start: datetime,
            end: datetime,
            limit: int | None,
        ) -> HistoricalDataResponse:
            candles = [
                OhlcCandle(
                    symbol=symbol,
                    timeframe=timeframe,
                    timestamp=NOW - timedelta(minutes=15 - 5 * index),
                    open=prices[0],
                    high=prices[1],
                    low=prices[2],
                    close=prices[3],
                    volume=10,
                )
                for index, prices in enumerate(
                    (
                        (1.100, 1.102, 1.099, 1.101),
                        (1.101, 1.105, 1.100, 1.104),
                        (1.104, 1.106, 1.103, 1.105),
                    )
                )
            ]
            return HistoricalDataResponse(
                status=MarketDataStatus.AVAILABLE,
                symbol=symbol,
                timeframe=timeframe,
                candles=candles,
                provider="fixture",
                retrieved_at=NOW,
            )

    response = run(
        MarketAnalysisPipeline(AvailableMarketData(), clock=lambda: NOW).analyze_pair(
            "EURUSD",
            [TimeFrame.M5],
            NOW - timedelta(hours=1),
            NOW,
        )
    )

    assert response.smc_analysis[0].source == "fixture"
    assert response.smc_analysis[0].fair_value_gaps.gaps[0].direction.value == "BULLISH"


def test_application_startup_and_health_do_not_import_mt5(
    monkeypatch,
) -> None:
    from app.market_data.providers import metatrader5

    def fail_if_mt5_imported(name: str) -> None:
        raise AssertionError(f"Unexpected provider import: {name}")

    monkeypatch.setattr(metatrader5, "import_module", fail_if_mt5_imported)
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200


def test_mt5_configured_startup_does_not_connect_to_terminal(
    monkeypatch,
) -> None:
    from app import main
    from app.core.config import Settings
    from app.market_data.providers import metatrader5

    class IdleScanner:
        config = WatchlistConfig.model_validate(
            {
                "watchlist": ["EURUSD"],
                "timeframes": ["M5"],
                "scanner": {"enabled": True, "interval_minutes": 15},
            }
        )

        async def scan_once(self, limit_per_timeframe: int = 200):
            raise AssertionError("Scheduled scan must wait before first execution")

    def fail_if_mt5_imported(name: str) -> None:
        raise AssertionError(f"Unexpected provider import: {name}")

    monkeypatch.setattr(
        main,
        "settings",
        Settings(market_data_provider="mt5", _env_file=None),
    )
    monkeypatch.setattr(main, "get_scanner_service", lambda: IdleScanner())
    monkeypatch.setattr(metatrader5, "import_module", fail_if_mt5_imported)
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200


def test_scanner_api_uses_shared_pipeline() -> None:
    market_data = RecordingMarketData()
    pipeline = MarketAnalysisPipeline(market_data, clock=lambda: NOW)
    config = WatchlistConfig.model_validate(
        {
            "watchlist": ["EURUSD"],
            "timeframes": ["M5"],
            "scanner": {"enabled": True},
        }
    )
    scanner = ScannerService(pipeline, config, clock=lambda: NOW)
    app.dependency_overrides[get_scanner_service] = lambda: scanner
    try:
        response = TestClient(app).post(
            "/api/v1/scanner/scan",
            json={"limit_per_timeframe": 10},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["results"][0]["symbol"] == "EURUSD"
    assert market_data.calls == [("EURUSD", TimeFrame.M5)]


def test_unconfigured_market_data_provider_returns_service_unavailable(
    monkeypatch,
) -> None:
    from app.core.config import get_settings
    from app.market_data.providers import metatrader5

    def fail_if_mt5_imported(name: str) -> None:
        raise AssertionError(f"Unexpected provider import: {name}")

    monkeypatch.setenv("MARKET_DATA_PROVIDER", "unconfigured")
    get_settings.cache_clear()
    get_analysis_pipeline.cache_clear()
    monkeypatch.setattr(metatrader5, "import_module", fail_if_mt5_imported)
    try:
        response = TestClient(app).post(
            "/api/v1/analysis/pair",
            json={
                "symbol": "EURUSD",
                "start": (NOW - timedelta(hours=1)).isoformat(),
                "end": NOW.isoformat(),
                "timeframes": ["M5"],
            },
        )
    finally:
        app.dependency_overrides.clear()
        get_analysis_pipeline.cache_clear()
        get_settings.cache_clear()

    assert response.status_code == 503
    assert "No live market-data provider" in response.json()["error"]["message"]
