from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.core.project_config import load_trading_config
from app.main import app
from app.risk.dependencies import get_risk_management_engine
from app.risk.engine import RiskManagementEngine

NOW = "2026-12-30T12:00:00Z"


def test_risk_api_returns_structured_validation_without_execution() -> None:
    engine = RiskManagementEngine(
        load_trading_config().risk_limits,
        clock=lambda: datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc),
    )
    app.dependency_overrides[get_risk_management_engine] = lambda: engine
    try:
        response = TestClient(app).post(
            "/api/v1/risk/validate",
            json={
                "symbol": "EURUSD",
                "direction": "LONG",
                "entry": 1.1,
                "stop_loss": 1.095,
                "take_profit": 1.11,
                "risk_percent": 0.5,
                "daily_risk_used_percent": 0.5,
                "current_theoretical_positions": 1,
                "account": {
                    "balance": 10000,
                    "currency": "USD",
                    "captured_at": NOW,
                    "source": "operator-provided",
                },
                "symbol_specifications": {
                    "contract_size": 100000,
                    "tick_size": 0.0001,
                    "tick_value_per_lot": 10,
                    "tick_value_currency": "USD",
                    "volume_step": 0.01,
                    "minimum_volume": 0.01,
                    "maximum_volume": 100,
                    "captured_at": NOW,
                    "source": "broker-provided",
                },
                "as_of": NOW,
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "VALID"
    assert response.json()["theoretical_position_size"] == 0.1
    assert "No broker operation was performed" in response.json()["disclaimer"]
