from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SMC Forex Trading Assistant"
    app_env: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    database_url: str = Field(
        default="postgresql+psycopg://smc:change-me@localhost:5432/smc_trading",
        validation_alias="DATABASE_URL",
    )
    market_data_provider: Literal["unconfigured", "mt5"] = "mt5"
    market_data_cache_ttl_seconds: int = Field(default=60, ge=0)
    market_data_stale_seconds: int = Field(default=300, ge=1)
    llm_provider: Literal["disabled", "openai"] = "disabled"
    llm_model: str = Field(default="gpt-4o-mini", min_length=1, max_length=128)
    llm_timeout_seconds: float = Field(
        default=30, gt=0, le=120, allow_inf_nan=False
    )
    openai_api_key: SecretStr | None = None

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise ValueError("log_level must be CRITICAL, ERROR, WARNING, INFO, or DEBUG")
        return normalized

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
