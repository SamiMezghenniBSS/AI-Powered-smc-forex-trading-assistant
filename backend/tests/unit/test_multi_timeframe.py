from asyncio import run
from datetime import datetime, timedelta, timezone

import pytest

from app.analysis.multi_timeframe_schemas import MultiTimeframeStatus
from app.analysis.dependencies import get_scanner_service
from app.analysis.services.multi_timeframe import MultiTimeframeAnalysisService
from app.analysis.services.smc_engine import SMCAnalysisEngine
from app.core.multi_timeframe_config import MultiTimeframeConfig
from app.core.project_config import WatchlistConfig, load_trading_config
from app.database.scanner_repository import SqlAlchemyScannerRepository
from app.risk.engine import RiskManagementEngine
from app.scanner.service import ScannerService
from sqlalchemy import create_engine
from app.main import app
from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.models import (
    HistoricalDataResponse,
    MarketDataStatus,
    OhlcCandle,
    TimeFrame,
)
from fastapi.testclient import TestClient

AS_OF = datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc)
INTERVALS = {
    TimeFrame.H4: timedelta(hours=4),
    TimeFrame.H1: timedelta(hours=1),
    TimeFrame.M15: timedelta(minutes=15),
    TimeFrame.M5: timedelta(minutes=5),
}


def trend_candles(timeframe: TimeFrame, direction: str) -> list[OhlcCandle]:
    interval = INTERVALS[timeframe]
    candles: list[OhlcCandle] = []
    base = 2.0 if direction == "BEARISH" else 1.1
    sign = -1 if direction == "BEARISH" else 1
    trend = 0 if direction == "NEUTRAL" else 1
    for index in range(20):
        phase = index % 4
        cycle = index // 4
        if phase == 1:
            midpoint = base + sign * (0.010 + 0.004 * cycle * trend)
        elif phase == 3:
            midpoint = base + sign * (0.001 + 0.004 * cycle * trend)
        else:
            midpoint = base + sign * (0.006 + 0.004 * cycle * trend)
        top, bottom = midpoint + 0.0005, midpoint - 0.0005
        candles.append(
            OhlcCandle(
                symbol="EURUSD",
                timeframe=timeframe,
                timestamp=AS_OF - interval * (19 - index) - interval,
                open=midpoint,
                high=top,
                low=bottom,
                close=midpoint,
                volume=1,
            )
        )
    return candles


class StubMarketData:
    def __init__(
        self,
        directions: dict[TimeFrame, str],
        unavailable: set[TimeFrame] | None = None,
        short: set[TimeFrame] | None = None,
    ) -> None:
        self.directions = directions
        self.unavailable = unavailable or set()
        self.short = short or set()
        self.calls: list[tuple[TimeFrame, datetime, datetime, int | None]] = []

    async def get_historical_ohlc(
        self,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: int | None = None,
    ) -> HistoricalDataResponse:
        self.calls.append((timeframe, start, end, limit))
        if timeframe in self.unavailable:
            return HistoricalDataResponse(
                status=MarketDataStatus.DATA_UNAVAILABLE,
                symbol=symbol,
                timeframe=timeframe,
                candles=[],
                provider="fixture",
                retrieved_at=AS_OF,
                reason="fixture has no timeframe data",
            )
        candles = trend_candles(timeframe, self.directions[timeframe])
        if timeframe in self.short:
            candles = candles[:5]
        return HistoricalDataResponse(
            status=MarketDataStatus.AVAILABLE,
            symbol=symbol,
            timeframe=timeframe,
            candles=candles,
            provider="fixture",
            retrieved_at=AS_OF,
        )


def service(
    directions: dict[TimeFrame, str],
    *,
    unavailable: set[TimeFrame] | None = None,
    short: set[TimeFrame] | None = None,
):
    market_data = StubMarketData(directions, unavailable, short)
    config = MultiTimeframeConfig(
        history_candles=20,
        minimum_candles=20,
    )
    return (
        MultiTimeframeAnalysisService(
            market_data,
            SMCAnalysisEngine(),
            config,
            clock=lambda: AS_OF,
        ),
        market_data,
    )


def test_bullish_alignment_retains_lower_timeframe_conflicts() -> None:
    analyzer, market_data = service(
        {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BEARISH",
            TimeFrame.M5: "BEARISH",
        }
    )
    result = run(analyzer.analyze("EURUSD"))

    assert result.status == MultiTimeframeStatus.BULLISH_ALIGNMENT
    assert result.overview.higher_timeframe_direction.value == "BULLISH"
    assert {item.timeframe for item in result.overview.conflicts} == {
        TimeFrame.M15,
        TimeFrame.M5,
    }
    assert result.overview.latest_bos
    assert result.overview.relevant_swing_levels
    assert result.overview.active_fair_value_gaps
    assert result.overview.potential_support
    assert result.overview.potential_resistance
    assert all(
        layer.latest_closed_timestamp == AS_OF for layer in result.timeframes
    )
    assert all(
        layer.latest_closed_candle is not None
        and layer.latest_closed_candle.timestamp
        + INTERVALS[layer.timeframe]
        == AS_OF
        for layer in result.timeframes
    )
    assert [item[0] for item in market_data.calls] == [
        TimeFrame.H4,
        TimeFrame.H1,
        TimeFrame.M15,
        TimeFrame.M5,
    ]
    assert all(item[3] == 20 for item in market_data.calls)


def test_bearish_alignment_is_deterministic() -> None:
    analyzer, _ = service(
        {
            TimeFrame.H4: "BEARISH",
            TimeFrame.H1: "BEARISH",
            TimeFrame.M15: "BEARISH",
            TimeFrame.M5: "BULLISH",
        }
    )
    first = run(analyzer.analyze("EURUSD"))
    second = run(analyzer.analyze("EURUSD"))

    assert first.status == MultiTimeframeStatus.BEARISH_ALIGNMENT
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert first.overview.conflicts[0].timeframe == TimeFrame.M5


def test_opposing_higher_and_intermediate_structure_is_mixed() -> None:
    analyzer, _ = service(
        {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BEARISH",
            TimeFrame.M15: "BULLISH",
            TimeFrame.M5: "BULLISH",
        }
    )
    result = run(analyzer.analyze("EURUSD"))

    assert result.status == MultiTimeframeStatus.MIXED_STRUCTURE
    assert result.overview.reason == "H4 and H1 directional structures conflict."


def test_unknown_m15_direction_does_not_erase_h4_h1_alignment() -> None:
    analyzer, _ = service(
        {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "NEUTRAL",
            TimeFrame.M5: "BEARISH",
        }
    )
    result = run(analyzer.analyze("EURUSD"))

    assert result.status == MultiTimeframeStatus.BULLISH_ALIGNMENT
    assert [conflict.timeframe for conflict in result.overview.conflicts] == [
        TimeFrame.M5
    ]
    assert result.timeframes[2].direction is None


def test_insufficient_structure_does_not_force_a_directional_overview() -> None:
    analyzer, _ = service(
        {
            TimeFrame.H4: "NEUTRAL",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BULLISH",
            TimeFrame.M5: "BULLISH",
        }
    )
    result = run(analyzer.analyze("EURUSD"))

    assert result.status == MultiTimeframeStatus.INSUFFICIENT_DATA
    assert result.overview.higher_timeframe_direction is None
    assert "directional structure is insufficient" in result.overview.reason


@pytest.mark.parametrize(
    ("unavailable", "short"),
    [
        ({TimeFrame.H4}, set()),
        (set(), {TimeFrame.H1}),
    ],
)
def test_required_missing_or_short_history_is_insufficient(
    unavailable: set[TimeFrame],
    short: set[TimeFrame],
) -> None:
    analyzer, _ = service(
        {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BULLISH",
            TimeFrame.M5: "BULLISH",
        },
        unavailable=unavailable,
        short=short,
    )
    result = run(analyzer.analyze("EURUSD"))

    assert result.status == MultiTimeframeStatus.INSUFFICIENT_DATA
    assert result.overview.reason is not None
    assert any(
        item.analysis_status.value == "INSUFFICIENT_DATA"
        for item in result.timeframes
    )


def test_m5_confirmation_can_be_disabled_without_affecting_required_layers() -> None:
    market_data = StubMarketData(
        {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BULLISH",
        }
    )
    config = MultiTimeframeConfig(
        include_confirmation=False,
        history_candles=20,
        minimum_candles=20,
    )
    analyzer = MultiTimeframeAnalysisService(
        market_data,
        SMCAnalysisEngine(),
        config,
        clock=lambda: AS_OF,
    )

    result = run(analyzer.analyze("EURUSD"))

    assert result.status == MultiTimeframeStatus.BULLISH_ALIGNMENT
    assert [layer.timeframe for layer in result.timeframes] == [
        TimeFrame.H4,
        TimeFrame.H1,
        TimeFrame.M15,
    ]


def test_unavailable_optional_m5_does_not_make_overview_insufficient() -> None:
    analyzer, _ = service(
        {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BULLISH",
        },
        unavailable={TimeFrame.M5},
    )

    result = run(analyzer.analyze("EURUSD"))

    assert result.status == MultiTimeframeStatus.BULLISH_ALIGNMENT
    confirmation = result.timeframes[-1]
    assert confirmation.timeframe == TimeFrame.M5
    assert confirmation.required is False
    assert confirmation.data_status == MarketDataStatus.DATA_UNAVAILABLE
    assert confirmation.latest_closed_candle is None


def test_future_analysis_cutoff_is_rejected() -> None:
    analyzer, _ = service(
        {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BULLISH",
            TimeFrame.M5: "BULLISH",
        }
    )
    with pytest.raises(InvalidMarketDataError, match="cannot be in the future"):
        run(analyzer.analyze("EURUSD", AS_OF + timedelta(minutes=5)))


def test_multi_timeframe_analysis_api_uses_configured_service() -> None:
    analyzer, _ = service(
        {
            TimeFrame.H4: "BULLISH",
            TimeFrame.H1: "BULLISH",
            TimeFrame.M15: "BULLISH",
            TimeFrame.M5: "BEARISH",
        }
    )
    scanner = ScannerService(
        analysis_service=analyzer,
        config=WatchlistConfig.model_validate(
            {
                "watchlist": ["EURUSD"],
                "timeframes": ["H4", "H1", "M15", "M5"],
                "scanner": {"enabled": True},
            }
        ),
        repository=SqlAlchemyScannerRepository(
            create_engine("sqlite+pysqlite:///:memory:")
        ),
        risk_engine=RiskManagementEngine(load_trading_config().risk_limits),
        clock=lambda: AS_OF,
    )
    app.dependency_overrides[get_scanner_service] = lambda: scanner
    try:
        response = TestClient(app).post(
            "/api/v1/analysis/multi-timeframe",
            json={"symbol": "eurusd"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "BULLISH_ALIGNMENT"
    assert response.json()["overview"]["conflicts"][0]["timeframe"] == "M5"
