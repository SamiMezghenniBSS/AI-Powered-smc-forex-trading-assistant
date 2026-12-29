from functools import lru_cache

from pydantic import Field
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
    market_data_provider: str = "fixture"
    market_data_cache_ttl_seconds: int = Field(default=60, ge=0)
    market_data_stale_seconds: int = Field(default=300, ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
