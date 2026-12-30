from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal, ROUND_FLOOR
from math import isfinite

from app.core.project_config import RiskLimits
from app.risk.schemas import (
    CheckStatus,
    RiskAssessmentRequest,
    RiskAssessmentResult,
    RiskCheck,
    RiskStatus,
    TradeDirection,
)


class RiskManagementEngine:
    """Deterministic setup review and theoretical risk sizing only."""

    def __init__(
        self,
        limits: RiskLimits,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.limits = limits
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def validate(self, request: RiskAssessmentRequest) -> RiskAssessmentResult:
        now = normalize_utc(self._clock())
        as_of = normalize_utc(request.as_of) if request.as_of else now
        checks: list[RiskCheck] = []
        invalid_reasons: list[str] = []
        missing_reasons: list[str] = []
        limit_reasons: list[str] = []
        distance: float | None = None
        reward: float | None = None
        ratio: float | None = None
        risk_budget: float | None = None
        position_size: float | None = None
        position_units: float | None = None
        monetary_risk: float | None = None
        currency: str | None = request.account.currency if request.account else None
        size_unavailable_reason: str | None = None

        if as_of > now:
            reason = "Analysis timestamp cannot be in the future."
            add_check(
                checks,
                "analysis_timestamp",
                CheckStatus.INSUFFICIENT_DATA,
                reason,
            )
            return RiskAssessmentResult(
                status=RiskStatus.INSUFFICIENT_DATA,
                symbol=request.symbol,
                direction=request.direction,
                as_of=as_of,
                checks=checks,
                rejection_reasons=[reason],
                position_size_unavailable_reason=reason,
            )

        if request.entry is None:
            missing_reasons.append("Entry price is required.")
        if request.take_profit is None:
            missing_reasons.append("Take-profit price is required.")
        if request.stop_loss is None:
            if self.limits.require_stop_loss:
                reason = "Stop-loss is required by the configured risk policy."
                invalid_reasons.append(reason)
                add_check(checks, "price_geometry", CheckStatus.FAILED, reason)
            else:
                missing_reasons.append("Stop-loss is needed to calculate risk and reward.")

        geometry_error = validate_setup_geometry(request)
        if geometry_error is not None:
            invalid_reasons.append(geometry_error)
            add_check(checks, "price_geometry", CheckStatus.FAILED, geometry_error)
        elif missing_reasons and (
            request.entry is None
            or request.stop_loss is None
            or request.take_profit is None
        ):
            add_check(
                checks,
                "price_geometry",
                CheckStatus.INSUFFICIENT_DATA,
                "Entry, stop-loss, and take-profit prices are needed for calculation.",
            )
        elif not invalid_reasons:
            entry = request.entry
            stop_loss = request.stop_loss
            take_profit = request.take_profit
            if entry is None or stop_loss is None or take_profit is None:
                missing_reasons.append("Entry, stop-loss, and take-profit are required.")
            else:
                entry_decimal = Decimal(str(entry))
                stop_decimal = Decimal(str(stop_loss))
                target_decimal = Decimal(str(take_profit))
                distance_decimal = abs(entry_decimal - stop_decimal)
                reward_decimal = abs(target_decimal - entry_decimal)
                distance = float(distance_decimal)
                reward = float(reward_decimal)
                ratio = float(reward_decimal / distance_decimal)
                if not isfinite(distance) or not isfinite(reward) or not isfinite(ratio):
                    invalid_reasons.append(
                        "Calculated price distance or risk/reward ratio is not finite."
                    )
                    distance = reward = ratio = None
                add_check(
                    checks,
                    "price_geometry",
                    CheckStatus.PASSED
                    if distance is not None
                    else CheckStatus.FAILED,
                    (
                        "Entry, stop-loss, and take-profit are correctly ordered for the direction."
                        if distance is not None
                        else invalid_reasons[-1]
                    ),
                )

        if request.risk_percent is None:
            missing_reasons.append("Proposed risk percent is required.")
            add_check(
                checks,
                "risk_percent",
                CheckStatus.INSUFFICIENT_DATA,
                "Proposed risk percent is required.",
            )
        elif not isfinite(request.risk_percent) or request.risk_percent <= 0:
            invalid_reasons.append(
                "Proposed risk percent must be finite and greater than zero."
            )
            add_check(
                checks,
                "risk_percent",
                CheckStatus.FAILED,
                invalid_reasons[-1],
            )
        else:
            add_limit_check(
                checks,
                "risk_per_trade",
                request.risk_percent <= self.limits.max_risk_per_trade_percent,
                "Proposed risk percent exceeds the configured per-trade limit.",
                request.risk_percent,
                self.limits.max_risk_per_trade_percent,
            )
            if request.risk_percent > self.limits.max_risk_per_trade_percent:
                limit_reasons.append(
                    "Proposed risk percent exceeds the configured per-trade limit."
                )

        if request.daily_risk_used_percent is None:
            missing_reasons.append(
                "Current daily risk usage is required to validate the daily cap."
            )
            add_check(
                checks,
                "daily_risk_context",
                CheckStatus.INSUFFICIENT_DATA,
                missing_reasons[-1],
            )
        elif (
            not isfinite(request.daily_risk_used_percent)
            or request.daily_risk_used_percent < 0
        ):
            invalid_reasons.append(
                "Daily risk used percent must be finite and cannot be negative."
            )
            add_check(checks, "daily_risk_context", CheckStatus.FAILED, invalid_reasons[-1])
        elif request.risk_percent is not None and isfinite(request.risk_percent):
            projected_daily = (
                request.daily_risk_used_percent + request.risk_percent
            )
            if not isfinite(projected_daily):
                invalid_reasons.append(
                    "Projected daily risk is outside the supported numeric range."
                )
                add_check(
                    checks,
                    "daily_risk",
                    CheckStatus.FAILED,
                    invalid_reasons[-1],
                )
            else:
                passed = projected_daily <= self.limits.max_daily_risk_percent
                add_limit_check(
                    checks,
                    "daily_risk",
                    passed,
                    "Projected daily risk exceeds the configured daily limit.",
                    projected_daily,
                    self.limits.max_daily_risk_percent,
                )
                if not passed:
                    limit_reasons.append(
                        "Projected daily risk exceeds the configured daily limit."
                    )

        if request.current_theoretical_positions is None:
            missing_reasons.append(
                "Current theoretical position count is required to validate concurrency."
            )
            add_check(
                checks,
                "concurrent_position_context",
                CheckStatus.INSUFFICIENT_DATA,
                missing_reasons[-1],
            )
        else:
            projected_positions = request.current_theoretical_positions + 1
            passed = (
                projected_positions
                <= self.limits.max_concurrent_theoretical_positions
            )
            add_limit_check(
                checks,
                "concurrent_theoretical_positions",
                passed,
                "Projected concurrent theoretical positions exceed the configured limit.",
                float(projected_positions),
                float(self.limits.max_concurrent_theoretical_positions),
            )
            if not passed:
                limit_reasons.append(
                    "Projected concurrent theoretical positions exceed the configured limit."
                )

        if ratio is not None:
            passed = ratio >= self.limits.min_risk_reward_ratio
            add_limit_check(
                checks,
                "minimum_risk_reward_ratio",
                passed,
                "Risk/reward ratio is below the configured minimum.",
                ratio,
                self.limits.min_risk_reward_ratio,
            )
            if not passed:
                limit_reasons.append(
                    "Risk/reward ratio is below the configured minimum."
                )

        if request.account is None:
            reason = "Account balance and currency are required for a complete risk assessment."
            missing_reasons.append(reason)
            size_unavailable_reason = reason
            add_check(
                checks,
                "account_information",
                CheckStatus.INSUFFICIENT_DATA,
                reason,
            )
        elif request.account.captured_at > as_of:
            reason = (
                "Account information was captured after the analysis timestamp."
            )
            missing_reasons.append(reason)
            size_unavailable_reason = reason
            add_check(
                checks,
                "account_information",
                CheckStatus.INSUFFICIENT_DATA,
                reason,
            )
        else:
            add_check(
                checks,
                "account_information",
                CheckStatus.PASSED,
                f"Account balance is supplied in {request.account.currency}.",
            )

        if request.symbol_specifications is None:
            missing_reasons.append(
                "Broker symbol specifications are required for theoretical position sizing."
            )
            size_unavailable_reason = missing_reasons[-1]
            add_check(
                checks,
                "broker_symbol_specifications",
                CheckStatus.INSUFFICIENT_DATA,
                missing_reasons[-1],
            )
        elif request.symbol_specifications.captured_at > as_of:
            missing_reasons.append(
                "Broker symbol specifications were captured after the analysis timestamp."
            )
            size_unavailable_reason = missing_reasons[-1]
            add_check(
                checks,
                "broker_symbol_specifications",
                CheckStatus.INSUFFICIENT_DATA,
                missing_reasons[-1],
            )
        else:
            add_check(
                checks,
                "broker_symbol_specifications",
                CheckStatus.PASSED,
                "Broker contract, tick, and volume specifications are supplied.",
            )

        if (
            request.account is not None
            and request.account.captured_at <= as_of
            and request.risk_percent is not None
            and isfinite(request.risk_percent)
            and request.risk_percent > 0
        ):
            candidate_budget = (
                request.account.balance * request.risk_percent / 100
            )
            if isfinite(candidate_budget):
                risk_budget = candidate_budget
            else:
                missing_reasons.append(
                    "Theoretical risk budget is outside the supported numeric range."
                )
                size_unavailable_reason = missing_reasons[-1]

        if (
            request.account is not None
            and request.account.captured_at <= as_of
            and request.symbol_specifications is not None
            and request.symbol_specifications.captured_at <= as_of
            and distance is not None
            and risk_budget is not None
        ):
            spec = request.symbol_specifications
            if spec.tick_value_currency != request.account.currency:
                missing_reasons.append(
                    "Tick value currency differs from account currency; conversion data is unavailable."
                )
                size_unavailable_reason = missing_reasons[-1]
                add_check(
                    checks,
                    "theoretical_position_size",
                    CheckStatus.INSUFFICIENT_DATA,
                    size_unavailable_reason,
                )
            else:
                theoretical = calculate_theoretical_size(
                    distance,
                    risk_budget,
                    spec.tick_size,
                    spec.tick_value_per_lot,
                    spec.volume_step,
                    spec.minimum_volume,
                    spec.maximum_volume,
                    spec.contract_size,
                )
                position_size = theoretical.volume
                position_units = theoretical.units
                monetary_risk = theoretical.monetary_risk
                if theoretical.rejection_reason:
                    limit_reasons.append(theoretical.rejection_reason)
                    add_check(
                        checks,
                        "minimum_broker_volume",
                        CheckStatus.FAILED,
                        theoretical.rejection_reason,
                    )
                else:
                    add_check(
                        checks,
                        "theoretical_position_size",
                        CheckStatus.PASSED,
                        (
                            "Position size uses broker tick size/value, contract size, "
                            "and volume step; it is rounded down to the broker step."
                        ),
                        position_size,
                        spec.maximum_volume,
                    )

        if invalid_reasons:
            status = RiskStatus.INVALID
            rejection_reasons = invalid_reasons + limit_reasons + missing_reasons
        elif limit_reasons:
            status = RiskStatus.RISK_LIMIT_EXCEEDED
            rejection_reasons = limit_reasons + missing_reasons
        elif missing_reasons:
            status = RiskStatus.INSUFFICIENT_DATA
            rejection_reasons = missing_reasons
        else:
            status = RiskStatus.VALID
            rejection_reasons = []
            add_check(
                checks,
                "required_risk_context",
                CheckStatus.PASSED,
                "Account, daily exposure, position count, and broker specifications are available.",
            )

        if status == RiskStatus.INSUFFICIENT_DATA and size_unavailable_reason is None:
            size_unavailable_reason = "Required risk or instrument information is unavailable."

        return RiskAssessmentResult(
            status=status,
            symbol=request.symbol,
            direction=request.direction,
            as_of=as_of,
            stop_loss_distance=distance,
            potential_reward=reward,
            risk_reward_ratio=ratio,
            risk_percent=request.risk_percent,
            theoretical_risk_budget=risk_budget,
            theoretical_position_size=position_size,
            theoretical_position_units=position_units,
            theoretical_monetary_risk=monetary_risk,
            monetary_risk_currency=currency,
            position_size_unit="lots" if position_size is not None else None,
            position_size_unavailable_reason=size_unavailable_reason,
            checks=checks,
            rejection_reasons=unique_reasons(rejection_reasons),
        )


def validate_setup_geometry(request: RiskAssessmentRequest) -> str | None:
    required_prices = {
        "entry": request.entry,
        "take-profit": request.take_profit,
    }
    for name, value in required_prices.items():
        if value is None:
            continue
        if not isfinite(value) or value <= 0:
            return f"{name.capitalize()} price must be finite and greater than zero."

    if request.stop_loss is None:
        return None
    if not isfinite(request.stop_loss) or request.stop_loss <= 0:
        return "Stop-loss price must be finite and greater than zero."
    if request.entry is None or request.take_profit is None:
        return None

    if request.direction == TradeDirection.LONG:
        if not request.stop_loss < request.entry < request.take_profit:
            return "Long setup requires stop-loss < entry < take-profit."
    elif not request.take_profit < request.entry < request.stop_loss:
        return "Short setup requires take-profit < entry < stop-loss."
    return None


class TheoreticalSize:
    def __init__(
        self,
        volume: float | None,
        units: float | None,
        monetary_risk: float | None,
        rejection_reason: str | None = None,
    ) -> None:
        self.volume = volume
        self.units = units
        self.monetary_risk = monetary_risk
        self.rejection_reason = rejection_reason


def calculate_theoretical_size(
    stop_distance: float,
    risk_budget: float,
    tick_size: float,
    tick_value_per_lot: float,
    volume_step: float,
    minimum_volume: float,
    maximum_volume: float,
    contract_size: float,
) -> TheoreticalSize:
    values = (
        stop_distance,
        risk_budget,
        tick_size,
        tick_value_per_lot,
        volume_step,
        minimum_volume,
        maximum_volume,
        contract_size,
    )
    if any(not isfinite(value) or value <= 0 for value in values):
        return TheoreticalSize(
            None,
            None,
            None,
            "Invalid broker sizing inputs; theoretical position size is unavailable.",
        )

    stop = Decimal(str(stop_distance))
    budget = Decimal(str(risk_budget))
    tick = Decimal(str(tick_size))
    tick_value = Decimal(str(tick_value_per_lot))
    step = Decimal(str(volume_step))
    minimum = Decimal(str(minimum_volume))
    maximum = Decimal(str(maximum_volume))
    contract = Decimal(str(contract_size))
    risk_per_lot = (stop / tick) * tick_value
    raw_volume = budget / risk_per_lot
    capped_volume = min(raw_volume, maximum)
    step_count = (capped_volume / step).to_integral_value(rounding=ROUND_FLOOR)
    volume = step_count * step

    if volume < minimum:
        minimum_risk = minimum * risk_per_lot
        return TheoreticalSize(
            None,
            None,
            None,
            (
                f"Minimum broker volume would risk {minimum_risk:.8g}, "
                f"above the theoretical risk budget {risk_budget:.8g}."
            ),
        )

    monetary_risk = volume * risk_per_lot
    units = volume * contract
    volume_float = float(volume)
    units_float = float(units)
    monetary_risk_float = float(monetary_risk)
    if not all(
        isfinite(value)
        for value in (volume_float, units_float, monetary_risk_float)
    ):
        return TheoreticalSize(
            None,
            None,
            None,
            "Calculated broker sizing values exceed the supported numeric range.",
        )
    return TheoreticalSize(
        volume=volume_float,
        units=units_float,
        monetary_risk=monetary_risk_float,
    )


def add_check(
    checks: list[RiskCheck],
    name: str,
    status: CheckStatus,
    reason: str,
    actual: float | None = None,
    limit: float | None = None,
) -> None:
    checks.append(
        RiskCheck(
            name=name,
            status=status,
            reason=reason,
            actual_value=actual,
            limit_value=limit,
        )
    )


def add_limit_check(
    checks: list[RiskCheck],
    name: str,
    passed: bool,
    failure_reason: str,
    actual: float,
    limit: float,
) -> None:
    add_check(
        checks,
        name,
        CheckStatus.PASSED if passed else CheckStatus.FAILED,
        "Configured guardrail passed." if passed else failure_reason,
        actual,
        limit,
    )


def unique_reasons(reasons: list[str]) -> list[str]:
    return list(dict.fromkeys(reasons))


def normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
