import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.market_data.symbols import normalize_mt5_symbol


class MT5HealthResponse(BaseModel):
    status: Literal["healthy"] = "healthy"
    connected: bool
    terminal_name: str = Field(min_length=1, max_length=128)
    terminal_version: str = Field(min_length=1, max_length=64)
    terminal_build: int = Field(ge=0)


class MT5TerminalInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connected: bool
    name: str = Field(min_length=1, max_length=128)
    company: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=64)
    build: int = Field(ge=0)


class MT5AccountInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str = Field(min_length=1, max_length=16)
    leverage: int = Field(ge=1)
    trade_mode: Literal["demo", "contest", "real", "unknown"]


class MT5SymbolInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    description: str = Field(default="", max_length=256)
    visible: bool
    digits: int = Field(ge=0, le=16)
    currency_base: str = Field(default="", max_length=16)
    currency_profit: str = Field(default="", max_length=16)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return normalize_mt5_symbol(value)


class MT5SymbolAvailability(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    available: bool
    selected: bool
    selection_attempted: bool = False
    reason: str | None = None

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return normalize_mt5_symbol(value)
