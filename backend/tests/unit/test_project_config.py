from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.project_config import (
    RiskLimits,
    WatchlistConfig,
    load_smc_config,
    load_trading_config,
    load_watchlist_config,
)
from app.core.multi_timeframe_config import (
    load_multi_timeframe_config,
    MultiTimeframeConfig,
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
    assert config.scanner.setup_expiration_hours == 24
    assert config.scanner.closed_candles_only is True
    assert config.scanner.manual_analysis_enabled is True
    assert config.scanner.automatic_order_execution_enabled is False
    assert config.symbol_mappings == {}


def test_watchlist_maps_a_pair_to_its_broker_suffix() -> None:
    config = WatchlistConfig.model_validate(
        {
            "watchlist": ["EURUSD"],
            "symbol_mappings": {"eurusd": "EURUSD.pro"},
            "timeframes": ["H1"],
            "scanner": {},
        }
    )

    assert config.broker_symbol_for("EURUSD") == "EURUSD.pro"


def test_watchlist_rejects_mappings_to_a_different_pair() -> None:
    with pytest.raises(ValidationError, match="preserve the FX pair"):
        WatchlistConfig.model_validate(
            {
                "watchlist": ["EURUSD"],
                "symbol_mappings": {"EURUSD": "GBPUSD.a"},
                "timeframes": ["H1"],
                "scanner": {},
            }
        )


def test_loads_configurable_risk_limits() -> None:
    config = load_trading_config(PROJECT_ROOT / "config" / "trading.yaml")

    assert config.risk_limits.max_risk_per_trade_percent == 0.5
    assert config.risk_limits.max_daily_risk_percent == 1.5
    assert config.risk_limits.min_risk_reward_ratio == 2.0
    assert config.risk_limits.max_concurrent_theoretical_positions == 3
    assert config.risk_limits.require_stop_loss is True


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_risk_limits_reject_non_finite_values(value: float) -> None:
    with pytest.raises(ValidationError):
        RiskLimits(max_risk_per_trade_percent=value)


def test_loads_smc_detector_configuration() -> None:
    config = load_smc_config(PROJECT_ROOT / "config" / "smc.yaml")

    assert config.swings.left_bars == 2
    assert config.swings.right_bars == 2
    assert config.order_blocks.search_window == 5
    assert config.order_blocks.zone_boundary == "FULL_RANGE"


def test_rejects_invalid_smc_detector_configuration(tmp_path: Path) -> None:
    path = tmp_path / "smc.yaml"
    path.write_text(
        "swings:\n  left_bars: 0\n  right_bars: 2\n"
        "order_blocks:\n  search_window: 5\n  zone_boundary: BODY\n",
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        load_smc_config(path)


def test_loads_multi_timeframe_roles_and_history_defaults() -> None:
    config = load_multi_timeframe_config(
        PROJECT_ROOT / "config" / "multi_timeframe.yaml"
    )

    assert config.higher_timeframe == "H4"
    assert config.intermediate_timeframe == "H1"
    assert config.areas_timeframe == "M15"
    assert config.confirmation_timeframe == "M5"
    assert config.include_confirmation is True
    assert config.history_candles >= config.minimum_candles
    assert config.requested_timeframes == (
        config.higher_timeframe,
        config.intermediate_timeframe,
        config.areas_timeframe,
        config.confirmation_timeframe,
    )


def test_multi_timeframe_settings_reject_duplicate_roles() -> None:
    with pytest.raises(ValidationError, match="unique timeframes"):
        MultiTimeframeConfig(
            higher_timeframe="H4",
            intermediate_timeframe="H4",
        )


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
        "  max_daily_risk_percent: 2.0\n"
        "  max_weekly_loss_percent: 1.0\n"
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
