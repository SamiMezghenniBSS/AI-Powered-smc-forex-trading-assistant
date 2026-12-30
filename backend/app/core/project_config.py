from pathlib import Path
import re
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.analysis.smc_schemas import SMCConfig
from app.market_data.models import TimeFrame


class StrictConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ScannerSettings(StrictConfigModel):
    enabled: bool = True
    interval_minutes: int = Field(default=15, ge=1)
    closed_candles_only: Literal[True] = True
    manual_analysis_enabled: bool = True
    automatic_order_execution_enabled: Literal[False] = False


class WatchlistConfig(StrictConfigModel):
    watchlist: list[str] = Field(min_length=1)
    timeframes: list[TimeFrame] = Field(min_length=1)
    scanner: ScannerSettings

    @field_validator("watchlist")
    @classmethod
    def validate_symbols(cls, symbols: list[str]) -> list[str]:
        normalized = [symbol.upper() for symbol in symbols]
        if any(re.fullmatch(r"[A-Z]{6}", symbol) is None for symbol in normalized):
            raise ValueError("watchlist entries must be six-letter FX symbols")
        if len(normalized) != len(set(normalized)):
            raise ValueError("watchlist entries must be unique")
        return normalized

    @field_validator("timeframes")
    @classmethod
    def validate_timeframes(cls, timeframes: list[TimeFrame]) -> list[TimeFrame]:
        if len(timeframes) != len(set(timeframes)):
            raise ValueError("timeframes must be unique")
        return timeframes


class RiskLimits(StrictConfigModel):
    max_risk_per_trade_percent: float = Field(
        default=0.5, gt=0, le=5, allow_inf_nan=False
    )
    max_daily_risk_percent: float = Field(
        default=1.5, gt=0, le=10, allow_inf_nan=False
    )
    min_risk_reward_ratio: float = Field(
        default=2.0, gt=0, le=100, allow_inf_nan=False
    )
    max_concurrent_theoretical_positions: int = Field(default=3, ge=1, le=10)
    max_weekly_loss_percent: float = Field(
        default=3.0, gt=0, le=20, allow_inf_nan=False
    )
    require_stop_loss: bool = True

    @model_validator(mode="after")
    def validate_loss_limits(self) -> "RiskLimits":
        if self.max_daily_risk_percent < self.max_risk_per_trade_percent:
            raise ValueError("daily risk limit must be at least the per-trade risk limit")
        if self.max_weekly_loss_percent < self.max_daily_risk_percent:
            raise ValueError("weekly loss limit must be at least the daily risk limit")
        return self


class TradingConfig(StrictConfigModel):
    risk_limits: RiskLimits


def _project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _load_yaml_mapping(path: Path) -> dict[str, object]:
    try:
        with path.open(encoding="utf-8") as config_file:
            content = yaml.safe_load(config_file)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML configuration in {path}: {exc}") from exc

    if not isinstance(content, dict):
        raise ValueError(f"Configuration in {path} must contain a YAML mapping.")
    return content


def load_watchlist_config(path: Path | None = None) -> WatchlistConfig:
    config_path = path or _project_root() / "config" / "watchlist.yaml"
    return WatchlistConfig.model_validate(_load_yaml_mapping(config_path))


def load_trading_config(path: Path | None = None) -> TradingConfig:
    config_path = path or _project_root() / "config" / "trading.yaml"
    return TradingConfig.model_validate(_load_yaml_mapping(config_path))


def load_smc_config(path: Path | None = None) -> SMCConfig:
    config_path = path or _project_root() / "config" / "smc.yaml"
    return SMCConfig.model_validate(_load_yaml_mapping(config_path))
