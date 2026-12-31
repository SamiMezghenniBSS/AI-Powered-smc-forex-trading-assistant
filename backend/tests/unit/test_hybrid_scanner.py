from asyncio import gather, run
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.analysis.multi_timeframe_schemas import AnalysisParameters
from app.analysis.dependencies import get_scanner_service
from app.analysis.services.multi_timeframe import MultiTimeframeAnalysisService
from app.analysis.services.smc_engine import SMCAnalysisEngine
from app.core.multi_timeframe_config import MultiTimeframeConfig
from app.core.project_config import WatchlistConfig, load_trading_config
from app.database.scanner_repository import SqlAlchemyScannerRepository
from app.market_data.exceptions import ProviderUnavailableError
from app.market_data.models import HistoricalDataResponse, MarketDataStatus, OhlcCandle, TimeFrame
from app.market_data.schemas.broker import BrokerRiskInputs
from app.risk.engine import RiskManagementEngine
from app.risk.schemas import RiskStatus
from app.scanner.schemas import RiskProposal, SetupStatus
from app.scanner.controller import ScannerController
from app.scanner.dependencies import get_scanner_controller
from app.main import app
from app.scanner.service import (
    ScannerService,
    SetupTransitionError,
    TimeframeConflictAcknowledgementRequired,
)
from fastapi.testclient import TestClient

NOW = datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc)
INTERVALS = {
    TimeFrame.H4: timedelta(hours=4),
    TimeFrame.H1: timedelta(hours=1),
    TimeFrame.M15: timedelta(minutes=15),
    TimeFrame.M5: timedelta(minutes=5),
}


def trend_candles(
    symbol: str,
    timeframe: TimeFrame,
    direction: str,
) -> list[OhlcCandle]:
    interval = INTERVALS[timeframe]
    base = 2.0 if direction == "BEARISH" else 1.1
    sign = -1 if direction == "BEARISH" else 1
    trend = 0 if direction == "NEUTRAL" else 1
    candles: list[OhlcCandle] = []
    for index in range(20):
        phase = index % 4
        cycle = index // 4
        if phase == 1:
            midpoint = base + sign * (0.010 + 0.004 * cycle * trend)
        elif phase == 3:
            midpoint = base + sign * (0.001 + 0.004 * cycle * trend)
        else:
            midpoint = base + sign * (0.006 + 0.004 * cycle * trend)
        candles.append(
            OhlcCandle(
                symbol=symbol,
                timeframe=timeframe,
                timestamp=NOW - interval * (19 - index) - interval,
                open=midpoint,
                high=midpoint + 0.0005,
                low=midpoint - 0.0005,
                close=midpoint,
                volume=1,
            )
        )
    return candles


class FixtureMarketData:
    def __init__(
        self,
        directions: dict[TimeFrame, str],
        failing_symbols: set[str] | None = None,
    ) -> None:
        self.directions = directions
        self.failing_symbols = failing_symbols or set()
        self.calls: list[tuple[str, TimeFrame, int | None]] = []

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> HistoricalDataResponse:
        self.calls.append((symbol, timeframe, limit))
        if symbol in self.failing_symbols:
            raise ProviderUnavailableError(f"fixture has no data for {symbol}")
        return HistoricalDataResponse(
            status=MarketDataStatus.AVAILABLE,
            symbol=symbol,
            timeframe=timeframe,
            candles=trend_candles(symbol, timeframe, self.directions[timeframe]),
            provider="fixture",
            retrieved_at=NOW,
        )


class FixtureRiskProvider:
    async def get_risk_inputs(self, symbol: str) -> BrokerRiskInputs:
        return BrokerRiskInputs(
            balance=10_000,
            account_currency="USD",
            contract_size=100_000,
            tick_size=0.00001,
            tick_value_per_lot=1,
            volume_step=0.01,
            minimum_volume=0.01,
            maximum_volume=100,
            captured_at=NOW,
            source="fixture",
        )


def make_scanner(
    directions: dict[TimeFrame, str] | None = None,
    *,
    watchlist: list[str] | None = None,
    symbol_mappings: dict[str, str] | None = None,
    failing_symbols: set[str] | None = None,
    risk_provider: FixtureRiskProvider | None = None,
) -> tuple[ScannerService, SqlAlchemyScannerRepository, FixtureMarketData]:
    market_data = FixtureMarketData(
        directions
        or {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BULLISH",
            TimeFrame.M5: "BULLISH",
        },
        failing_symbols,
    )
    timeframe_config = MultiTimeframeConfig(
        history_candles=20,
        minimum_candles=20,
    )
    analysis_service = MultiTimeframeAnalysisService(
        market_data,
        SMCAnalysisEngine(),
        timeframe_config,
        clock=lambda: NOW,
    )
    config = WatchlistConfig.model_validate(
        {
            "watchlist": watchlist or ["EURUSD"],
            "symbol_mappings": symbol_mappings or {},
            "timeframes": ["H4", "H1", "M15", "M5"],
            "scanner": {
                "enabled": True,
                "interval_minutes": 15,
                "setup_expiration_hours": 24,
                "manual_analysis_enabled": True,
            },
        }
    )
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    repository = SqlAlchemyScannerRepository(engine)
    scanner = ScannerService(
        analysis_service=analysis_service,
        config=config,
        repository=repository,
        risk_engine=RiskManagementEngine(
            load_trading_config().risk_limits,
            clock=lambda: NOW,
        ),
        risk_input_provider=risk_provider,
        clock=lambda: NOW,
    )
    return scanner, repository, market_data


def long_proposal() -> RiskProposal:
    return RiskProposal(
        entry=1.100,
        stop_loss=1.099,
        take_profit=1.102,
        risk_percent=0.5,
    )


def test_scan_persists_results_and_deduplicates_setup_history() -> None:
    scanner, repository, _ = make_scanner()

    first = run(scanner.scan_once())
    second = run(scanner.scan_once())
    history = scanner.setup_history(limit=10, offset=0)

    assert first.status.value == "COMPLETE"
    assert first.results[0].setup is not None
    assert first.results[0].setup.status == SetupStatus.DETECTED
    assert second.results[0].setup is not None
    assert second.results[0].setup.id == first.results[0].setup.id
    assert second.results[0].setup.status == SetupStatus.WAITING_CONFIRMATION
    assert len(history) == 1
    assert [event.status for event in history[0].events] == [
        SetupStatus.DETECTED,
        SetupStatus.WAITING_CONFIRMATION,
    ]
    assert repository.latest_scan() == second


def test_scan_continues_after_individual_symbol_failure() -> None:
    scanner, _, _ = make_scanner(
        watchlist=["EURUSD", "GBPUSD"],
        failing_symbols={"GBPUSD"},
    )

    response = run(scanner.scan_once())

    assert response.status.value == "INCOMPLETE"
    assert [item.symbol for item in response.results] == ["EURUSD", "GBPUSD"]
    assert response.results[0].analysis is not None
    assert response.results[1].analysis is None
    assert "GBPUSD" in response.results[1].error


def test_manual_analysis_uses_scanner_pipeline_mapping_and_overrides() -> None:
    scanner, _, market_data = make_scanner(
        symbol_mappings={"EURUSD": "EURUSD.pro"},
    )

    response = run(
        scanner.analyze_manually(
            symbol="EURUSD",
            timeframe_config=MultiTimeframeConfig(
                history_candles=20,
                minimum_candles=20,
                include_confirmation=False,
            ),
            analysis_parameters=AnalysisParameters(history_candles=40),
        )
    )

    assert response.analysis.symbol == "EURUSD.pro"
    assert response.analysis_run_id
    assert all(call[0] == "EURUSD.pro" for call in market_data.calls)
    assert all(call[2] == 40 for call in market_data.calls)
    assert {call[1] for call in market_data.calls} == {
        TimeFrame.H4,
        TimeFrame.H1,
        TimeFrame.M15,
    }


def test_user_confirmation_requires_valid_risk_and_is_never_an_order() -> None:
    scanner, repository, _ = make_scanner(risk_provider=FixtureRiskProvider())
    scan = run(scanner.scan_once())
    setup = scan.results[0].setup
    assert setup is not None

    confirmed = run(
        scanner.confirm_setup(
            setup.id,
            long_proposal(),
            acknowledge_timeframe_conflicts=False,
            approved=True,
        )
    )

    assert confirmed.risk_assessment.status == RiskStatus.VALID
    assert confirmed.setup.status == SetupStatus.CONFIRMED
    assert repository.risk_exposure(NOW) == (0.5, 1)
    with pytest.raises(SetupTransitionError):
        run(
            scanner.confirm_setup(
                setup.id,
                long_proposal(),
                acknowledge_timeframe_conflicts=False,
                approved=True,
            )
        )


def test_concurrent_confirmation_only_counts_one_theoretical_setup() -> None:
    scanner, repository, _ = make_scanner(risk_provider=FixtureRiskProvider())
    setup = run(scanner.scan_once()).results[0].setup
    assert setup is not None

    async def confirm_concurrently():
        return await gather(
            scanner.confirm_setup(
                setup.id,
                long_proposal(),
                acknowledge_timeframe_conflicts=False,
                approved=True,
            ),
            scanner.confirm_setup(
                setup.id,
                long_proposal(),
                acknowledge_timeframe_conflicts=False,
                approved=True,
            ),
            return_exceptions=True,
        )

    results = run(confirm_concurrently())

    assert sum(isinstance(result, Exception) for result in results) == 1
    assert repository.risk_exposure(NOW) == (0.5, 1)
    history = scanner.setup_history(limit=10, offset=0)
    assert sum(event.status == SetupStatus.CONFIRMED for event in history[0].events) == 1


def test_missing_mt5_risk_inputs_keep_setup_waiting() -> None:
    scanner, _, _ = make_scanner()
    setup = run(scanner.scan_once()).results[0].setup
    assert setup is not None

    result = run(
        scanner.confirm_setup(
            setup.id,
            long_proposal(),
            acknowledge_timeframe_conflicts=False,
            approved=True,
        )
    )

    assert result.risk_assessment.status == RiskStatus.INSUFFICIENT_DATA
    assert result.setup.status == SetupStatus.WAITING_CONFIRMATION


def test_conflicting_timeframes_require_explicit_user_acknowledgement() -> None:
    scanner, _, _ = make_scanner(
        directions={
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BULLISH",
            TimeFrame.M5: "BEARISH",
        },
        risk_provider=FixtureRiskProvider(),
    )
    setup = run(scanner.scan_once()).results[0].setup
    assert setup is not None

    with pytest.raises(TimeframeConflictAcknowledgementRequired):
        run(
            scanner.confirm_setup(
                setup.id,
                long_proposal(),
                acknowledge_timeframe_conflicts=False,
                approved=True,
            )
        )


def test_risk_rejection_invalidates_and_expiration_transition_are_persisted() -> None:
    rejected_scanner, rejected_repository, _ = make_scanner(
        risk_provider=FixtureRiskProvider(),
    )
    rejected_setup = run(rejected_scanner.scan_once()).results[0].setup
    assert rejected_setup is not None
    rejected = run(
        rejected_scanner.confirm_setup(
            rejected_setup.id,
            RiskProposal(
                entry=1.100,
                stop_loss=1.099,
                take_profit=1.102,
                risk_percent=0.75,
            ),
            acknowledge_timeframe_conflicts=False,
            approved=True,
        )
    )
    assert rejected.risk_assessment.status == RiskStatus.RISK_LIMIT_EXCEEDED
    assert rejected.setup.status == SetupStatus.REJECTED
    assert rejected_repository.setup_history(10, 0)[0].events[-1].status == SetupStatus.REJECTED

    invalidated_scanner, invalidated_repository, _ = make_scanner()
    invalidated_setup = run(invalidated_scanner.scan_once()).results[0].setup
    assert invalidated_setup is not None
    count = invalidated_repository.invalidate_opposite_setups(
        symbol="EURUSD",
        direction="BEARISH",
        happened_at=NOW + timedelta(minutes=1),
        reason="A later bearish M15 BOS invalidated the bullish candidate.",
        analysis_run_id="later-analysis",
    )
    assert count == 1
    assert invalidated_repository.get_setup(invalidated_setup.id).status == SetupStatus.INVALIDATED

    expired_scanner, expired_repository, _ = make_scanner()
    expired_setup = run(expired_scanner.scan_once()).results[0].setup
    assert expired_setup is not None
    assert expired_repository.expire_setups(NOW + timedelta(hours=25)) == 1
    assert expired_repository.get_setup(expired_setup.id).status == SetupStatus.EXPIRED


def test_m15_bos_must_align_with_h4_h1_for_candidate_detection() -> None:
    scanner, _, _ = make_scanner(
        directions={
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BEARISH",
            TimeFrame.M5: "BEARISH",
        }
    )

    result = run(scanner.scan_once())

    assert result.results[0].analysis is not None
    assert result.results[0].analysis.status.value == "BULLISH_ALIGNMENT"
    assert result.results[0].setup is None
    assert scanner.setup_history(limit=10, offset=0) == []


def test_concurrent_scans_do_not_duplicate_a_setup() -> None:
    scanner, _, _ = make_scanner()

    async def run_concurrently():
        return await gather(scanner.scan_once(), scanner.scan_once())

    responses = run(run_concurrently())
    history = scanner.setup_history(limit=10, offset=0)

    assert len(responses) == 2
    assert len(history) == 1
    assert history[0].status == SetupStatus.WAITING_CONFIRMATION


def test_scanner_controller_start_and_stop_are_idempotent() -> None:
    scanner, _, _ = make_scanner()
    controller = ScannerController(scanner)

    async def exercise() -> None:
        await controller.start()
        await controller.start()
        assert controller.running
        await controller.stop()
        await controller.stop()
        assert not controller.running

    run(exercise())


def test_scanner_control_and_watchlist_api() -> None:
    scanner, _, _ = make_scanner(risk_provider=FixtureRiskProvider())
    controller = ScannerController(scanner)
    app.dependency_overrides[get_scanner_service] = lambda: scanner
    app.dependency_overrides[get_scanner_controller] = lambda: controller
    try:
        with TestClient(app) as client:
            initial = client.get("/api/v1/scanner/status")
            started = client.post("/api/v1/scanner/start")
            stopped = client.post("/api/v1/scanner/stop")
            watchlist = client.get("/api/v1/scanner/watchlist")
            updated = client.put(
                "/api/v1/scanner/watchlist",
                json={
                    "entries": [
                        {
                            "symbol": "EURUSD",
                            "broker_symbol": "EURUSD.pro",
                            "enabled": True,
                        },
                        {
                            "symbol": "GBPUSD",
                            "broker_symbol": "GBPUSD",
                            "enabled": False,
                        },
                    ]
                },
            )
            manual = client.post(
                "/api/v1/scanner/analyze",
                json={
                    "symbol": "EURUSD",
                    "timeframe_config": {
                        "history_candles": 20,
                        "minimum_candles": 20,
                        "include_confirmation": False,
                    },
                    "analysis_parameters": {"history_candles": 40},
                },
            )
            pair_manual = client.post(
                "/api/v1/analysis/pair",
                json={"symbol": "EURUSD"},
            )
            triggered_scan = client.post("/api/v1/scanner/scan")
            latest = client.get("/api/v1/scanner/results/latest")
            history = client.get("/api/v1/scanner/setups/history")
            setup_id = triggered_scan.json()["results"][0]["setup"]["id"]
            confirmation = client.post(
                f"/api/v1/scanner/setups/{setup_id}/confirm",
                json={
                    "proposal": {
                        "entry": 1.100,
                        "stop_loss": 1.099,
                        "take_profit": 1.102,
                        "risk_percent": 0.5,
                    },
                    "confirm": True,
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert initial.status_code == 200
    assert started.json()["running"] is True
    assert stopped.json()["running"] is False
    assert watchlist.json()[0]["broker_symbol"] == "EURUSD"
    assert updated.status_code == 200
    assert updated.json()[0]["broker_symbol"] == "EURUSD.pro"
    assert updated.json()[1]["enabled"] is False
    assert manual.status_code == 200
    assert manual.json()["analysis"]["symbol"] == "EURUSD.pro"
    assert pair_manual.status_code == 200
    assert pair_manual.json()["analysis"]["symbol"] == "EURUSD.pro"
    assert triggered_scan.status_code == 200
    assert latest.json()["id"] == triggered_scan.json()["id"]
    assert history.status_code == 200
    assert confirmation.status_code == 200
    assert confirmation.json()["setup"]["status"] == "CONFIRMED"
