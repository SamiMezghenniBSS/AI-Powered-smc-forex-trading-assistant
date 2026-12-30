import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_default_settings() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "SMC Forex Trading Assistant"
    assert settings.app_env == "development"
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.market_data_provider == "mt5"
    assert settings.llm_provider == "disabled"
    assert settings.openai_api_key is None


def test_settings_normalize_log_level() -> None:
    settings = Settings(log_level="debug", _env_file=None)

    assert settings.log_level == "DEBUG"


def test_settings_reject_invalid_log_level() -> None:
    with pytest.raises(ValidationError, match="log_level"):
        Settings(log_level="verbose", _env_file=None)


def test_settings_reject_negative_cache_ttl() -> None:
    with pytest.raises(ValidationError):
        Settings(market_data_cache_ttl_seconds=-1, _env_file=None)


def test_openai_key_is_masked_and_timeout_is_validated() -> None:
    settings = Settings(openai_api_key="test-secret", _env_file=None)

    assert str(settings.openai_api_key) == "**********"
    with pytest.raises(ValidationError):
        Settings(llm_timeout_seconds=float("inf"), _env_file=None)
