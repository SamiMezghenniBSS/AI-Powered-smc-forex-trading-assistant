from app.core.config import Settings


def test_default_settings() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "SMC Forex Trading Assistant"
    assert settings.app_env == "development"
    assert settings.api_v1_prefix == "/api/v1"
