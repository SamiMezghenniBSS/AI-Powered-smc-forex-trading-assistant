from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.project_config import (
    load_trading_config,
    load_watchlist_config,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def test_loads_watchlist_and_scanner_defaults() -> None:
    config = load_watchlist_config(PROJECT_ROOT / "config" / "watchlist.yaml")

    assert config.watchlist == [
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "USDCHF",
        "USDCAD",
        "AUDUSD",
        "NZDUSD",
    ]
    assert config.timeframes == ["H4", "H1", "M15", "M5"]
    assert config.scanner.enabled is True
    assert config.scanner.interval_minutes == 15
    assert config.scanner.closed_candles_only is True
    assert config.scanner.manual_analysis_enabled is True
    assert config.scanner.automatic_order_execution_enabled is False


def test_loads_configurable_risk_limits() -> None:
    config = load_trading_config(PROJECT_ROOT / "config" / "trading.yaml")

    assert config.risk_limits.max_risk_per_trade_percent == 0.5
    assert config.risk_limits.require_stop_loss is True


def test_rejects_unknown_timeframe(tmp_path: Path) -> None:
    path = tmp_path / "watchlist.yaml"
    path.write_text(
        "watchlist: [EURUSD]\ntimeframes: [M1]\nscanner: {}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        load_watchlist_config(path)


def test_rejects_enabled_order_execution(tmp_path: Path) -> None:
    path = tmp_path / "watchlist.yaml"
    path.write_text(
        "watchlist: [EURUSD]\ntimeframes: [H1]\n"
        "scanner:\n  automatic_order_execution_enabled: true\n",
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        load_watchlist_config(path)


def test_rejects_weekly_loss_limit_below_daily_limit(tmp_path: Path) -> None:
    path = tmp_path / "trading.yaml"
    path.write_text(
        "risk_limits:\n"
        "  max_risk_per_trade_percent: 0.5\n"
        "  max_daily_loss_percent: 2.0\n"
        "  max_weekly_loss_percent: 1.0\n"
        "  max_open_positions: 2\n"
        "  require_stop_loss: true\n",
        encoding="utf-8",
    )

    with pytest.raises(ValidationError, match="weekly loss"):
        load_trading_config(path)


def test_rejects_invalid_yaml(tmp_path: Path) -> None:
    path = tmp_path / "watchlist.yaml"
    path.write_text("watchlist: [EURUSD\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid YAML"):
        load_watchlist_config(path)
