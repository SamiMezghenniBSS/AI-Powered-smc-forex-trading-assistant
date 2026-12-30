from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.market_data.models import TimeFrame


class MultiTimeframeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    higher_timeframe: TimeFrame = TimeFrame.H4
    intermediate_timeframe: TimeFrame = TimeFrame.H1
    areas_timeframe: TimeFrame = TimeFrame.M15
    confirmation_timeframe: TimeFrame = TimeFrame.M5
    include_confirmation: bool = True
    history_candles: int = Field(default=200, ge=20, le=5000)
    minimum_candles: int = Field(default=20, ge=4, le=5000)

    @model_validator(mode="after")
    def validate_roles(self) -> "MultiTimeframeConfig":
        configured = [
            self.higher_timeframe,
            self.intermediate_timeframe,
            self.areas_timeframe,
            self.confirmation_timeframe,
        ]
        if len(configured) != len(set(configured)):
            raise ValueError("Multi-timeframe roles must use unique timeframes")
        if self.minimum_candles > self.history_candles:
            raise ValueError("minimum_candles cannot exceed history_candles")
        return self

    @property
    def requested_timeframes(self) -> tuple[TimeFrame, ...]:
        values = [
            self.higher_timeframe,
            self.intermediate_timeframe,
            self.areas_timeframe,
        ]
        if self.include_confirmation:
            values.append(self.confirmation_timeframe)
        return tuple(values)


def load_multi_timeframe_config(path: Path | None = None) -> MultiTimeframeConfig:
    config_path = path or (
        Path(__file__).resolve().parents[3] / "config" / "multi_timeframe.yaml"
    )
    try:
        with config_path.open(encoding="utf-8") as config_file:
            values = yaml.safe_load(config_file)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid multi-timeframe configuration in {config_path}: {exc}") from exc
    if not isinstance(values, dict):
        raise ValueError(
            f"Multi-timeframe configuration in {config_path} must be a YAML mapping."
        )
    return MultiTimeframeConfig.model_validate(values)
