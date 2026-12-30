from datetime import datetime, timezone

import pytest

from app.core.project_config import load_trading_config
from app.risk.engine import RiskManagementEngine
from app.risk.schemas import (
    AccountRiskInformation,
    BrokerSymbolSpecifications,
    RiskAssessmentRequest,
    RiskStatus,
    TradeDirection,
)

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
LIMITS = load_trading_config().risk_limits


def account() -> AccountRiskInformation:
    return AccountRiskInformation(
        balance=10_000,
        currency="USD",
        captured_at=NOW,
        source="manual-test-fixture",
    )


def specifications() -> BrokerSymbolSpecifications:
    return BrokerSymbolSpecifications(
        contract_size=100_000,
        tick_size=0.0001,
        tick_value_per_lot=10,
        tick_value_currency="USD",
        volume_step=0.01,
        minimum_volume=0.01,
        maximum_volume=100,
        captured_at=NOW,
        source="broker-test-fixture",
    )


def request(**overrides: object) -> RiskAssessmentRequest:
    values: dict[str, object] = {
        "symbol": "EURUSD",
        "direction": TradeDirection.LONG,
        "entry": 1.1000,
        "stop_loss": 1.0950,
        "take_profit": 1.1100,
        "risk_percent": 0.5,
        "daily_risk_used_percent": 0.5,
        "current_theoretical_positions": 1,
        "account": account(),
        "symbol_specifications": specifications(),
        "as_of": NOW,
    }
    values.update(overrides)
    return RiskAssessmentRequest.model_validate(values)


def test_valid_setup_calculates_prices_risk_and_broker_sized_volume() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(request())

    assert result.status == RiskStatus.VALID
    assert result.stop_loss_distance == pytest.approx(0.005)
    assert result.potential_reward == pytest.approx(0.01)
    assert result.risk_reward_ratio == pytest.approx(2.0)
    assert result.theoretical_risk_budget == pytest.approx(50)
    assert result.theoretical_position_size == pytest.approx(0.1)
    assert result.theoretical_position_units == pytest.approx(10_000)
    assert result.theoretical_monetary_risk == pytest.approx(50)
    assert result.monetary_risk_currency == "USD"


def test_valid_short_setup_uses_directional_stop_and_target_ordering() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(
            direction=TradeDirection.SHORT,
            entry=1.1000,
            stop_loss=1.1050,
            take_profit=1.0900,
        )
    )

    assert result.status == RiskStatus.VALID
    assert result.risk_reward_ratio == pytest.approx(2.0)


def test_long_stop_loss_above_entry_is_invalid() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(stop_loss=1.1010)
    )

    assert result.status == RiskStatus.INVALID
    assert any("stop-loss < entry < take-profit" in reason for reason in result.rejection_reasons)


def test_missing_required_stop_loss_is_invalid() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(stop_loss=None)
    )

    assert result.status == RiskStatus.INVALID
    assert result.theoretical_position_size is None
    assert "Stop-loss is required" in result.rejection_reasons[0]


def test_reward_below_configured_ratio_is_rejected() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(take_profit=1.1050)
    )

    assert result.status == RiskStatus.RISK_LIMIT_EXCEEDED
    assert result.risk_reward_ratio == pytest.approx(1.0)
    assert any("below the configured minimum" in reason for reason in result.rejection_reasons)


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"risk_percent": 0.6}, "per-trade limit"),
        (
            {"daily_risk_used_percent": 1.1, "risk_percent": 0.5},
            "daily limit",
        ),
        (
            {"current_theoretical_positions": 3},
            "concurrent theoretical positions",
        ),
    ],
)
def test_trade_daily_and_concurrent_risk_caps_are_enforced(
    overrides: dict[str, object],
    reason: str,
) -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(**overrides)
    )

    assert result.status == RiskStatus.RISK_LIMIT_EXCEEDED
    assert any(reason in item for item in result.rejection_reasons)


def test_missing_account_information_prevents_money_and_position_sizing() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(account=None)
    )

    assert result.status == RiskStatus.INSUFFICIENT_DATA
    assert result.theoretical_risk_budget is None
    assert result.theoretical_monetary_risk is None
    assert result.theoretical_position_size is None
    assert "Account balance and currency" in result.position_size_unavailable_reason


def test_missing_symbol_specifications_prevents_position_sizing() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(symbol_specifications=None)
    )

    assert result.status == RiskStatus.INSUFFICIENT_DATA
    assert result.theoretical_risk_budget == pytest.approx(50)
    assert result.theoretical_position_size is None
    assert result.theoretical_monetary_risk is None
    assert "Broker symbol specifications" in result.position_size_unavailable_reason


def test_tick_value_currency_mismatch_does_not_guess_conversion() -> None:
    spec = specifications().model_copy(update={"tick_value_currency": "EUR"})
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(symbol_specifications=spec)
    )

    assert result.status == RiskStatus.INSUFFICIENT_DATA
    assert result.theoretical_position_size is None
    assert "conversion data is unavailable" in result.position_size_unavailable_reason


def test_missing_daily_or_concurrency_context_is_insufficient() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(
            daily_risk_used_percent=None,
            current_theoretical_positions=None,
        )
    )

    assert result.status == RiskStatus.INSUFFICIENT_DATA
    assert result.theoretical_position_size is not None
    assert len(result.rejection_reasons) == 2


def test_no_valid_position_size_when_broker_minimum_exceeds_budget() -> None:
    spec = specifications().model_copy(
        update={
            "minimum_volume": 1,
            "maximum_volume": 100,
        }
    )
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(symbol_specifications=spec)
    )

    assert result.status == RiskStatus.RISK_LIMIT_EXCEEDED
    assert result.theoretical_position_size is None
    assert any("Minimum broker volume" in reason for reason in result.rejection_reasons)


def test_non_finite_projected_daily_risk_is_invalid() -> None:
    result = RiskManagementEngine(LIMITS, clock=lambda: NOW).validate(
        request(daily_risk_used_percent=1e308, risk_percent=1e308)
    )

    assert result.status == RiskStatus.INVALID
    assert any("outside the supported numeric range" in reason for reason in result.rejection_reasons)
