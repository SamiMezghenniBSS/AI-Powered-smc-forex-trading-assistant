import json
from asyncio import run
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from app.agent.providers.errors import (
    LLMConfigurationError,
    LLMProviderError,
    LLMResponseError,
    LLMTimeoutError,
)
from app.agent.dependencies import get_agent_analysis_service
from app.agent.providers.interface import LLMProvider
from app.agent.providers.openai import OpenAIProvider
from app.agent.schemas import (
    AgentAnalysisRequest,
    AgentConfidence,
    AgentDecision,
    AgentStatus,
)
from app.agent.services.analysis import AgentAnalysisService
from app.analysis.multi_timeframe_schemas import (
    MultiTimeframeAnalysis,
    MultiTimeframeOverview,
    MultiTimeframeStatus,
    TimeframeAnalysis,
    TimeframeConflict,
    TimeframeRole,
)
from app.analysis.smc_schemas import DetectionStatus, StructureDirection
from app.core.project_config import load_trading_config
from app.market_data.models import MarketDataStatus, OhlcCandle, TimeFrame
from app.risk.engine import RiskManagementEngine
from app.risk.schemas import (
    RiskAssessmentRequest,
    RiskStatus,
    TradeDirection,
)
from app.main import app
from fastapi.testclient import TestClient

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
TIMEFRAMES = (
    (TimeFrame.H4, TimeframeRole.HIGHER),
    (TimeFrame.H1, TimeframeRole.INTERMEDIATE),
    (TimeFrame.M15, TimeframeRole.AREAS),
    (TimeFrame.M5, TimeframeRole.CONFIRMATION),
)
INTERVAL_SECONDS = {
    TimeFrame.H4: 14_400,
    TimeFrame.H1: 3_600,
    TimeFrame.M15: 900,
    TimeFrame.M5: 300,
}


class StubMultiTimeframeService:
    def __init__(self, result: MultiTimeframeAnalysis) -> None:
        self.result = result

    async def analyze(
        self,
        symbol: str,
        as_of: datetime | None = None,
    ) -> MultiTimeframeAnalysis:
        del symbol, as_of
        return self.result


class StubLLMProvider:
    def __init__(self, response: str) -> None:
        self.response = response
        self.calls: list[tuple[str, str]] = []

    async def complete(self, system_prompt: str, evidence_json: str) -> str:
        self.calls.append((system_prompt, evidence_json))
        return self.response


class TimeoutLLMProvider:
    async def complete(self, system_prompt: str, evidence_json: str) -> str:
        del system_prompt, evidence_json
        raise TimeoutError


class FailingLLMProvider:
    async def complete(self, system_prompt: str, evidence_json: str) -> str:
        del system_prompt, evidence_json
        raise LLMProviderError("Provider request failed safely.")


def make_analysis(
    *,
    status: MultiTimeframeStatus = MultiTimeframeStatus.BULLISH_ALIGNMENT,
    unavailable: bool = False,
    conflict: bool = False,
    forming_candle: bool = False,
) -> MultiTimeframeAnalysis:
    directions = {
        TimeFrame.H4: StructureDirection.BULLISH,
        TimeFrame.H1: StructureDirection.BULLISH,
        TimeFrame.M15: StructureDirection.BULLISH,
        TimeFrame.M5: StructureDirection.BULLISH,
    }
    if status == MultiTimeframeStatus.MIXED_STRUCTURE:
        directions[TimeFrame.H1] = StructureDirection.BEARISH
    if conflict:
        directions[TimeFrame.M15] = StructureDirection.BEARISH
    if unavailable:
        directions[TimeFrame.H4] = None

    layers = [
        TimeframeAnalysis(
            timeframe=timeframe,
            role=role,
            required=role != TimeframeRole.CONFIRMATION,
            data_status=(
                MarketDataStatus.DATA_UNAVAILABLE
                if unavailable and timeframe == TimeFrame.H4
                else MarketDataStatus.AVAILABLE
            ),
            analysis_status=(
                DetectionStatus.INSUFFICIENT_DATA
                if unavailable and timeframe == TimeFrame.H4
                else DetectionStatus.CONFIRMED
            ),
            source="deterministic-test-fixture",
            candle_count=0 if unavailable and timeframe == TimeFrame.H4 else 40,
            latest_closed_timestamp=NOW,
            latest_closed_candle=(
                None
                if unavailable and timeframe == TimeFrame.H4
                else OhlcCandle(
                    symbol="EURUSD",
                    timeframe=timeframe,
                    timestamp=(
                        NOW
                        if forming_candle and timeframe == TimeFrame.H1
                        else NOW - timedelta(seconds=INTERVAL_SECONDS[timeframe])
                    ),
                    open=1.1,
                    high=1.101,
                    low=1.099,
                    close=1.1005,
                    volume=1,
                )
            ),
            direction=directions[timeframe],
            smc=None,
            reason="Fixture has no H4 candles." if unavailable and timeframe == TimeFrame.H4 else None,
        )
        for timeframe, role in TIMEFRAMES
    ]
    conflicts = []
    if conflict or status == MultiTimeframeStatus.MIXED_STRUCTURE:
        conflicts.append(
            TimeframeConflict(
                timeframe=TimeFrame.M15 if conflict else TimeFrame.H1,
                role=TimeframeRole.AREAS if conflict else TimeframeRole.INTERMEDIATE,
                higher_timeframe_direction=StructureDirection.BULLISH,
                timeframe_direction=StructureDirection.BEARISH,
                as_of=NOW,
                evidence="Lower timeframe structure conflicts with H4 bias.",
            )
        )
    overview_status = (
        MultiTimeframeStatus.INSUFFICIENT_DATA
        if unavailable
        else status
    )
    overview = MultiTimeframeOverview(
        symbol="EURUSD",
        as_of=NOW,
        status=overview_status,
        higher_timeframe=TimeFrame.H4,
        higher_timeframe_direction=(
            None if unavailable else StructureDirection.BULLISH
        ),
        latest_bos=[],
        latest_choch=[],
        relevant_swing_levels=[],
        active_order_blocks=[],
        active_fair_value_gaps=[],
        potential_support=[],
        potential_resistance=[],
        conflicts=conflicts,
        evidence=["H4 and H1 structure are bullish."],
        reason="Required evidence is unavailable." if unavailable else None,
    )
    return MultiTimeframeAnalysis(
        symbol="EURUSD",
        as_of=NOW,
        status=overview_status,
        timeframes=layers,
        overview=overview,
    )


def narrative_json(
    analysis: MultiTimeframeAnalysis,
    *,
    decision: str = "BUY_BIAS",
    confidence: str = "MODERATE",
    status: str = "POSSIBLE",
    explanation: str | None = None,
) -> str:
    return json.dumps(
        {
            "decision": decision,
            "confidence": confidence,
            "status": status,
            "timeframe_analysis": [
                {
                    "timeframe": layer.timeframe.value,
                    "explanation": (
                        f"{layer.timeframe.value} has "
                        f"{layer.direction.value if layer.direction else 'unknown'} structure."
                    ),
                }
                for layer in analysis.timeframes
            ],
            "scenarios": [
                {
                    "direction": "BULLISH",
                    "description": "Bullish continuation remains a possible scenario.",
                }
            ],
            "invalidation_conditions": [],
            "missing_confirmations": [],
            "beginner_friendly_explanation": (
                explanation
                or (
                    "The confirmed higher-timeframe structure is bullish. "
                    "This is an evidence summary, not an entry signal."
                )
            ),
        }
    )


def risk_request(**overrides: Any) -> RiskAssessmentRequest:
    values: dict[str, Any] = {
        "symbol": "EURUSD",
        "direction": TradeDirection.LONG,
        "entry": 1.1,
        "stop_loss": 1.095,
        "take_profit": 1.11,
        "risk_percent": 0.5,
        "daily_risk_used_percent": 0.5,
        "current_theoretical_positions": 1,
        "account": {
            "balance": 10_000,
            "currency": "USD",
            "captured_at": NOW,
            "source": "operator-fixture",
        },
        "symbol_specifications": {
            "contract_size": 100_000,
            "tick_size": 0.0001,
            "tick_value_per_lot": 10,
            "tick_value_currency": "USD",
            "volume_step": 0.01,
            "minimum_volume": 0.01,
            "maximum_volume": 100,
            "captured_at": NOW,
            "source": "broker-fixture",
        },
        "as_of": NOW,
    }
    values.update(overrides)
    return RiskAssessmentRequest.model_validate(values)


def make_service(
    analysis: MultiTimeframeAnalysis,
    provider: LLMProvider,
) -> AgentAnalysisService:
    return AgentAnalysisService(
        multi_timeframe=StubMultiTimeframeService(analysis),
        risk_engine=RiskManagementEngine(
            load_trading_config().risk_limits,
            clock=lambda: NOW,
        ),
        provider=provider,
    )


def test_missing_required_market_data_returns_without_calling_llm() -> None:
    provider = StubLLMProvider("{}")
    service = make_service(make_analysis(unavailable=True), provider)

    result = run(service.analyze(AgentAnalysisRequest(symbol="EURUSD", as_of=NOW)))

    assert result.decision == AgentDecision.DATA_UNAVAILABLE
    assert result.status == AgentStatus.DATA_UNAVAILABLE
    assert result.confidence == AgentConfidence.LOW
    assert not provider.calls
    assert result.market_data[0].status == MarketDataStatus.DATA_UNAVAILABLE


def test_forming_candle_is_rejected_before_llm_call() -> None:
    provider = StubLLMProvider("{}")
    service = make_service(make_analysis(forming_candle=True), provider)

    result = run(service.analyze(AgentAnalysisRequest(symbol="EURUSD", as_of=NOW)))

    assert result.decision == AgentDecision.DATA_UNAVAILABLE
    assert not provider.calls
    assert result.market_data[1].status == MarketDataStatus.DATA_INVALID
    assert result.market_data[1].latest_closed_candle is None


def test_malformed_llm_json_is_rejected() -> None:
    service = make_service(make_analysis(), StubLLMProvider("{not-json"))

    with pytest.raises(LLMResponseError, match="malformed"):
        run(service.analyze(AgentAnalysisRequest(symbol="EURUSD", as_of=NOW)))


def test_numeric_price_in_llm_prose_is_rejected() -> None:
    analysis = make_analysis()
    provider = StubLLMProvider(
        narrative_json(analysis, explanation="EURUSD has reached 1.1010.")
    )
    service = make_service(analysis, provider)

    with pytest.raises(LLMResponseError, match="numeric values"):
        run(service.analyze(AgentAnalysisRequest(symbol="EURUSD", as_of=NOW)))


def test_conflicting_timeframes_force_wait_even_if_llm_says_buy() -> None:
    analysis = make_analysis(conflict=True)
    provider = StubLLMProvider(
        narrative_json(
            analysis,
            decision="BUY_BIAS",
            confidence="HIGH",
            status="CONFIRMED",
        )
    )
    service = make_service(analysis, provider)

    result = run(service.analyze(AgentAnalysisRequest(symbol="EURUSD", as_of=NOW)))

    assert result.decision == AgentDecision.WAIT
    assert result.status == AgentStatus.WAITING_CONFIRMATION
    assert result.confidence == AgentConfidence.LOW
    assert result.conflicting_signals[0].timeframe == TimeFrame.M15


def test_risk_rejection_cannot_be_overridden_by_llm() -> None:
    analysis = make_analysis()
    provider = StubLLMProvider(
        narrative_json(analysis, decision="BUY_BIAS", status="CONFIRMED")
    )
    service = make_service(analysis, provider)

    result = run(
        service.analyze(
            AgentAnalysisRequest(
                symbol="EURUSD",
                as_of=NOW,
                risk_assessment=risk_request(risk_percent=0.6),
            )
        )
    )

    assert result.risk_assessment.status == RiskStatus.RISK_LIMIT_EXCEEDED
    assert result.decision == AgentDecision.WAIT
    assert result.status == AgentStatus.INVALIDATED
    assert result.entry_price is None
    assert any("per-trade limit" in reason for reason in result.missing_confirmations)


def test_risk_setup_opposing_confirmed_bias_is_not_exposed_as_valid_entry() -> None:
    analysis = make_analysis()
    provider = StubLLMProvider(
        narrative_json(analysis, decision="BUY_BIAS")
    )
    service = make_service(analysis, provider)
    proposed_short = risk_request(
        direction=TradeDirection.SHORT,
        stop_loss=1.105,
        take_profit=1.09,
    )

    result = run(
        service.analyze(
            AgentAnalysisRequest(
                symbol="EURUSD",
                as_of=NOW,
                risk_assessment=proposed_short,
            )
        )
    )

    assert result.risk_assessment.status == RiskStatus.VALID
    assert result.decision == AgentDecision.WAIT
    assert result.status == AgentStatus.INVALIDATED
    assert result.entry_price is None


def test_valid_result_uses_risk_engine_prices_and_not_llm_generated_levels() -> None:
    analysis = make_analysis()
    provider = StubLLMProvider(
        narrative_json(analysis, decision="BUY_BIAS", status="CONFIRMED")
    )
    service = make_service(analysis, provider)

    result = run(
        service.analyze(
            AgentAnalysisRequest(
                symbol="EURUSD",
                as_of=NOW,
                risk_assessment=risk_request(),
            )
        )
    )

    assert result.decision == AgentDecision.BUY_BIAS
    assert result.status == AgentStatus.POSSIBLE
    assert result.risk_assessment.status == RiskStatus.VALID
    assert result.entry_type == "USER_PROPOSED"
    assert result.entry_price == 1.1
    assert result.stop_loss == 1.095
    assert result.take_profit == 1.11
    sent_evidence = json.loads(provider.calls[0][1])
    assert sent_evidence["risk_engine"]["status"] == "VALID"
    assert sent_evidence["market_data"][0]["latest_closed_candle"]["close"] == 1.1005
    assert "10000" not in provider.calls[0][1]
    assert '"theoretical_position_size":' not in provider.calls[0][1]


def test_provider_timeout_is_reported_explicitly() -> None:
    service = make_service(make_analysis(), TimeoutLLMProvider())

    with pytest.raises(LLMTimeoutError, match="timed out"):
        run(service.analyze(AgentAnalysisRequest(symbol="EURUSD", as_of=NOW)))


def test_openai_provider_requires_key_without_logging_or_exposing_it() -> None:
    provider = OpenAIProvider(None, "test-model", 10)

    with pytest.raises(LLMConfigurationError, match="OPENAI_API_KEY is required"):
        run(provider.complete("system", "{}"))


def test_agent_api_returns_validated_structured_analysis() -> None:
    analysis = make_analysis()
    service = make_service(
        analysis,
        StubLLMProvider(narrative_json(analysis)),
    )
    app.dependency_overrides[get_agent_analysis_service] = lambda: service
    try:
        response = TestClient(app).post(
            "/api/v1/agent/analyze",
            json={"symbol": "EURUSD", "as_of": NOW.isoformat()},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "BUY_BIAS"
    assert body["status"] == "POSSIBLE"
    assert body["market_bias"] == "BULLISH"
    assert body["entry_price"] is None
    assert len(body["timeframe_analysis"]) == 4


def test_agent_api_sanitizes_provider_failure() -> None:
    service = make_service(make_analysis(), FailingLLMProvider())
    app.dependency_overrides[get_agent_analysis_service] = lambda: service
    try:
        response = TestClient(app).post(
            "/api/v1/agent/analyze",
            json={"symbol": "EURUSD", "as_of": NOW.isoformat()},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 502
    assert response.json()["error"]["message"] == "Provider request failed safely."
