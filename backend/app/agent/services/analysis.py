import asyncio
import json
import re

from pydantic import ValidationError

from app.agent.prompts.analysis import SYSTEM_PROMPT
from app.agent.providers.errors import LLMResponseError, LLMTimeoutError
from app.agent.providers.interface import LLMProvider
from app.agent.schemas import (
    AgentAnalysisRequest,
    AgentAnalysisResponse,
    AgentConfidence,
    AgentDecision,
    AgentMarketBias,
    AgentMarketDataEvidence,
    AgentNarrative,
    AgentSMCEvidence,
    AgentStatus,
    AgentTimeframeAnalysis,
    market_bias_for,
)
from app.analysis.multi_timeframe_schemas import (
    MultiTimeframeAnalysis,
    MultiTimeframeStatus,
    TimeframeAnalysis,
)
from app.analysis.smc_schemas import DetectionStatus
from app.analysis.services.multi_timeframe import MultiTimeframeAnalysisService
from app.market_data.models import MarketDataStatus, TimeFrame
from app.market_data.timeframes import timeframe_duration
from app.risk.engine import RiskManagementEngine
from app.risk.schemas import (
    RiskAssessmentRequest,
    RiskAssessmentResult,
    RiskStatus,
    TradeDirection,
)


class AgentAnalysisService:
    def __init__(
        self,
        multi_timeframe: MultiTimeframeAnalysisService,
        risk_engine: RiskManagementEngine,
        provider: LLMProvider,
        timeout_seconds: float = 30,
    ) -> None:
        self.multi_timeframe = multi_timeframe
        self.risk_engine = risk_engine
        self.provider = provider
        self.timeout_seconds = timeout_seconds

    async def analyze(
        self,
        request: AgentAnalysisRequest,
    ) -> AgentAnalysisResponse:
        analysis = await self.multi_timeframe.analyze(
            request.symbol,
            request.as_of,
        )
        risk_result = (
            self.risk_engine.validate(request.risk_assessment)
            if request.risk_assessment is not None
            else None
        )

        if not has_required_evidence(analysis):
            return unavailable_response(analysis, risk_result)

        evidence_json = serialize_evidence(analysis, risk_result)
        try:
            async with asyncio.timeout(self.timeout_seconds):
                raw_response = await self.provider.complete(
                    SYSTEM_PROMPT,
                    evidence_json,
                )
        except TimeoutError as exc:
            raise LLMTimeoutError("The configured AI provider timed out.") from exc

        if not isinstance(raw_response, str):
            raise LLMResponseError("The AI provider response was not text.")

        try:
            narrative = AgentNarrative.model_validate_json(raw_response)
        except ValidationError as exc:
            raise LLMResponseError(
                "The AI provider response was malformed or did not match the required schema."
            ) from exc
        if contains_numeric_claims(narrative):
            raise LLMResponseError(
                "AI prose contained numeric values; numerical output must come from validated data."
            )

        return build_response(
            analysis,
            risk_result,
            narrative,
            request.risk_assessment,
        )


def has_required_evidence(analysis: MultiTimeframeAnalysis) -> bool:
    required_layers = [layer for layer in analysis.timeframes if layer.required]
    return (
        analysis.status != MultiTimeframeStatus.INSUFFICIENT_DATA
        and bool(required_layers)
        and all(
            layer.data_status == MarketDataStatus.AVAILABLE
            and layer.analysis_status != DetectionStatus.INSUFFICIENT_DATA
            and has_valid_closed_candle(analysis, layer)
            for layer in required_layers
        )
    )


def has_valid_closed_candle(
    analysis: MultiTimeframeAnalysis,
    layer: TimeframeAnalysis,
) -> bool:
    candle = layer.latest_closed_candle
    if (
        candle is None
        or layer.data_status != MarketDataStatus.AVAILABLE
        or candle.symbol != analysis.symbol
        or candle.timeframe != layer.timeframe
        or layer.latest_closed_timestamp is None
    ):
        return False
    close_time = candle.timestamp + timeframe_duration(layer.timeframe)
    return close_time == layer.latest_closed_timestamp and close_time <= analysis.as_of


def contains_numeric_claims(narrative: AgentNarrative) -> bool:
    text_fields = [
        item.explanation for item in narrative.timeframe_analysis
    ] + [
        scenario.description for scenario in narrative.scenarios
    ] + narrative.invalidation_conditions + narrative.missing_confirmations + [
        narrative.beginner_friendly_explanation
    ]
    return any(
        re.search(r"(?<![A-Za-z0-9])\d+(?:\.\d+)?", text) is not None
        for text in text_fields
    )


def evidence_status(
    analysis: MultiTimeframeAnalysis,
    layer: TimeframeAnalysis,
) -> MarketDataStatus:
    if (
        layer.data_status == MarketDataStatus.AVAILABLE
        and not has_valid_closed_candle(analysis, layer)
    ):
        return MarketDataStatus.DATA_INVALID
    return layer.data_status


def serialize_evidence(
    analysis: MultiTimeframeAnalysis,
    risk: RiskAssessmentResult | None,
) -> str:
    risk_evidence = None
    if risk is not None:
        risk_evidence = {
            "status": risk.status.value,
            "risk_reward_ratio": risk.risk_reward_ratio,
            "risk_percent": risk.risk_percent,
            "checks": [
                {
                    "name": check.name,
                    "status": check.status.value,
                }
                for check in risk.checks
            ],
        }
    evidence = {
        "response_schema": AgentNarrative.model_json_schema(),
        "symbol": analysis.symbol,
        "market_data": [
            {
                "timeframe": layer.timeframe.value,
                "status": evidence_status(analysis, layer).value,
                "source": layer.source,
                "closed_candle_count": layer.candle_count,
                "latest_closed_timestamp": (
                    layer.latest_closed_timestamp.isoformat()
                    if has_valid_closed_candle(analysis, layer)
                    else None
                ),
                "latest_closed_candle": (
                    layer.latest_closed_candle.model_dump(mode="json")
                    if has_valid_closed_candle(analysis, layer)
                    else None
                ),
                "reason": layer.reason,
            }
            for layer in analysis.timeframes
        ],
        "smc_analysis": [
            layer.smc.model_dump(mode="json")
            for layer in analysis.timeframes
            if layer.smc is not None
        ],
        "multi_timeframe_analysis": {
            "symbol": analysis.symbol,
            "as_of": analysis.as_of.isoformat(),
            "status": analysis.status.value,
            "overview": analysis.overview.model_dump(mode="json"),
            "timeframes": [
                {
                    "timeframe": layer.timeframe.value,
                    "role": layer.role.value,
                    "required": layer.required,
                    "data_status": evidence_status(analysis, layer).value,
                    "analysis_status": layer.analysis_status.value,
                    "source": layer.source,
                    "candle_count": layer.candle_count,
                    "latest_closed_timestamp": (
                        layer.latest_closed_timestamp.isoformat()
                        if has_valid_closed_candle(analysis, layer)
                        else None
                    ),
                    "latest_closed_candle": (
                        layer.latest_closed_candle.model_dump(mode="json")
                        if has_valid_closed_candle(analysis, layer)
                        else None
                    ),
                    "direction": (
                        layer.direction.value if layer.direction else None
                    ),
                    "reason": layer.reason,
                }
                for layer in analysis.timeframes
            ],
        },
        "risk_engine": risk_evidence,
    }
    return json.dumps(evidence, separators=(",", ":"), sort_keys=True)


def unavailable_response(
    analysis: MultiTimeframeAnalysis,
    risk: RiskAssessmentResult | None,
) -> AgentAnalysisResponse:
    missing = [
        layer.reason or f"{layer.timeframe.value} market evidence is unavailable."
        for layer in analysis.timeframes
        if layer.required
        and (
            layer.data_status != MarketDataStatus.AVAILABLE
            or layer.analysis_status == DetectionStatus.INSUFFICIENT_DATA
            or not has_valid_closed_candle(analysis, layer)
        )
    ]
    if not missing and analysis.overview.reason:
        missing.append(analysis.overview.reason)
    if not missing:
        missing.append("Required market structure evidence is insufficient.")
    return AgentAnalysisResponse(
        symbol=analysis.symbol,
        decision=AgentDecision.DATA_UNAVAILABLE,
        confidence=AgentConfidence.LOW,
        status=AgentStatus.DATA_UNAVAILABLE,
        market_data=make_market_data_evidence(analysis),
        timeframe_analysis=make_timeframe_summaries(analysis, {}),
        market_bias=AgentMarketBias.UNDETERMINED,
        risk_assessment=risk,
        smc_evidence=make_smc_evidence(analysis),
        confluences=[],
        conflicting_signals=analysis.overview.conflicts,
        invalidation_conditions=[],
        missing_confirmations=unique(missing),
        possible_scenarios=[],
        beginner_friendly_explanation=(
            "There is not enough validated closed-candle evidence to produce "
            "an AI explanation. No market direction or setup was inferred."
        ),
        risk_explanation=explain_risk(risk),
    )


def build_response(
    analysis: MultiTimeframeAnalysis,
    risk: RiskAssessmentResult | None,
    narrative: AgentNarrative,
    risk_request: RiskAssessmentRequest | None,
) -> AgentAnalysisResponse:
    expected_timeframes = {layer.timeframe for layer in analysis.timeframes}
    supplied_timeframes = [item.timeframe for item in narrative.timeframe_analysis]
    if (
        len(supplied_timeframes) != len(set(supplied_timeframes))
        or set(supplied_timeframes) != expected_timeframes
    ):
        raise LLMResponseError(
            "The AI provider response did not explain exactly the supplied timeframes."
        )

    bias = market_bias_for(analysis.status)
    missing = list(narrative.missing_confirmations)
    blockers: list[str] = []
    conflicts = analysis.overview.conflicts
    unavailable_optional = [
        layer
        for layer in analysis.timeframes
        if not layer.required
        and (
            layer.data_status != MarketDataStatus.AVAILABLE
            or layer.analysis_status == DetectionStatus.INSUFFICIENT_DATA
            or not has_valid_closed_candle(analysis, layer)
        )
    ]
    if analysis.status == MultiTimeframeStatus.MIXED_STRUCTURE:
        blockers.append(analysis.overview.reason or "Higher timeframe structures conflict.")
    if conflicts:
        blockers.extend(item.evidence for item in conflicts)
    if unavailable_optional:
        blockers.extend(
            f"{layer.timeframe.value} optional confirmation data is unavailable."
            for layer in unavailable_optional
        )

    decision = narrative.decision
    status = AgentStatus.POSSIBLE
    confidence = narrative.confidence
    invalidation_conditions = list(narrative.invalidation_conditions)

    if risk is not None and risk.status in {
        RiskStatus.INVALID,
        RiskStatus.RISK_LIMIT_EXCEEDED,
    }:
        decision = AgentDecision.WAIT
        status = AgentStatus.INVALIDATED
        confidence = AgentConfidence.LOW
        missing.extend(risk.rejection_reasons)
        invalidation_conditions.append(
            "The proposed setup failed deterministic risk validation; this is not a market-price invalidation."
        )
    elif risk is not None and risk.status == RiskStatus.INSUFFICIENT_DATA:
        decision = AgentDecision.WAIT
        status = AgentStatus.WAITING_CONFIRMATION
        confidence = AgentConfidence.LOW
        missing.extend(risk.rejection_reasons)
    elif (
        risk is not None
        and bias_is_directional(market_bias_for(analysis.status))
        and not request_direction_matches_bias(
            risk, market_bias_for(analysis.status)
        )
    ):
        decision = AgentDecision.WAIT
        status = AgentStatus.INVALIDATED
        confidence = AgentConfidence.LOW
        missing.append(
            "The proposed setup direction conflicts with the deterministic multi-timeframe bias."
        )
        invalidation_conditions.append(
            "The proposed setup direction does not match the multi-timeframe bias."
        )
    elif blockers:
        decision = AgentDecision.WAIT
        status = AgentStatus.WAITING_CONFIRMATION
        confidence = AgentConfidence.LOW
        missing.extend(blockers)
    elif decision == AgentDecision.DATA_UNAVAILABLE:
        status = AgentStatus.DATA_UNAVAILABLE
        confidence = AgentConfidence.LOW
    elif decision == AgentDecision.WAIT:
        status = AgentStatus.WAITING_CONFIRMATION
    elif (
        (decision == AgentDecision.BUY_BIAS and bias != AgentMarketBias.BULLISH)
        or (decision == AgentDecision.SELL_BIAS and bias != AgentMarketBias.BEARISH)
    ):
        decision = AgentDecision.WAIT
        status = AgentStatus.WAITING_CONFIRMATION
        confidence = AgentConfidence.LOW
        missing.append(
            "The AI directional label did not match the deterministic multi-timeframe bias."
        )
    elif narrative.status == AgentStatus.DATA_UNAVAILABLE:
        decision = AgentDecision.DATA_UNAVAILABLE
        status = AgentStatus.DATA_UNAVAILABLE
        confidence = AgentConfidence.LOW
    else:
        # This phase does not implement deterministic entry-trigger validation.
        status = AgentStatus.POSSIBLE

    setup_is_supported = (
        risk is not None
        and risk.status == RiskStatus.VALID
        and risk_request is not None
        and analysis.status
        in {
            MultiTimeframeStatus.BULLISH_ALIGNMENT,
            MultiTimeframeStatus.BEARISH_ALIGNMENT,
        }
        and not conflicts
        and not unavailable_optional
        and request_direction_matches_bias(risk, bias)
        and decision
        in {
            AgentDecision.BUY_BIAS,
            AgentDecision.SELL_BIAS,
        }
    )
    if not setup_is_supported:
        missing.extend(
            [
                "No confirmed entry trigger is implemented in this phase.",
            ]
        )

    if risk is None:
        missing.append(
            "No proposed entry, stop-loss, or take-profit was supplied for risk validation."
        )
    elif risk.status != RiskStatus.VALID:
        missing.extend(risk.rejection_reasons)
    elif bias_is_directional(bias) and not request_direction_matches_bias(risk, bias):
        missing.append("The proposed setup direction conflicts with the multi-timeframe bias.")
    elif not bias_is_directional(bias):
        missing.append(
            "A directional multi-timeframe bias is not established for the proposed setup."
        )

    if not analysis.overview.latest_bos and not analysis.overview.latest_choch:
        missing.append("No confirmed BOS or CHOCH is available in the supplied analysis.")

    explanations = {
        item.timeframe: item.explanation
        for item in narrative.timeframe_analysis
    }
    confluences = (
        analysis.overview.evidence
        if bias in {AgentMarketBias.BULLISH, AgentMarketBias.BEARISH}
        and not conflicts
        else []
    )
    return AgentAnalysisResponse(
        symbol=analysis.symbol,
        decision=decision,
        confidence=confidence,
        status=status,
        market_data=make_market_data_evidence(analysis),
        timeframe_analysis=make_timeframe_summaries(analysis, explanations),
        market_bias=bias,
        entry_type="USER_PROPOSED" if setup_is_supported else None,
        entry_price=risk_request.entry if setup_is_supported and risk_request else None,
        stop_loss=(
            risk_request.stop_loss if setup_is_supported and risk_request else None
        ),
        take_profit=(
            risk_request.take_profit if setup_is_supported and risk_request else None
        ),
        risk_assessment=risk,
        smc_evidence=make_smc_evidence(analysis),
        confluences=confluences,
        conflicting_signals=conflicts,
        invalidation_conditions=unique(invalidation_conditions),
        missing_confirmations=unique(missing),
        possible_scenarios=narrative.scenarios,
        beginner_friendly_explanation=narrative.beginner_friendly_explanation,
        risk_explanation=explain_risk(risk),
    )


def make_timeframe_summaries(
    analysis: MultiTimeframeAnalysis,
    explanations: dict[TimeFrame, str],
) -> list[AgentTimeframeAnalysis]:
    return [
        AgentTimeframeAnalysis(
            timeframe=layer.timeframe,
            role=layer.role,
            required=layer.required,
            data_status=evidence_status(analysis, layer),
            analysis_status=layer.analysis_status,
            direction=layer.direction,
            latest_closed_timestamp=(
                layer.latest_closed_timestamp
                if has_valid_closed_candle(analysis, layer)
                else None
            ),
            explanation=explanations.get(
                layer.timeframe,
                layer.reason or "No confirmed directional conclusion is available.",
            ),
        )
        for layer in analysis.timeframes
    ]


def make_market_data_evidence(
    analysis: MultiTimeframeAnalysis,
) -> list[AgentMarketDataEvidence]:
    return [
        AgentMarketDataEvidence(
            timeframe=layer.timeframe,
            status=evidence_status(analysis, layer),
            source=layer.source,
            closed_candle_count=layer.candle_count,
            latest_closed_timestamp=(
                layer.latest_closed_timestamp
                if has_valid_closed_candle(analysis, layer)
                else None
            ),
            latest_closed_candle=(
                layer.latest_closed_candle
                if has_valid_closed_candle(analysis, layer)
                else None
            ),
            reason=(
                layer.reason
                or (
                    "No valid closed candle is available at the analysis cutoff."
                    if evidence_status(analysis, layer) == MarketDataStatus.DATA_INVALID
                    else None
                )
            ),
        )
        for layer in analysis.timeframes
    ]


def make_smc_evidence(analysis: MultiTimeframeAnalysis) -> AgentSMCEvidence:
    return AgentSMCEvidence(
        confirmed_bos=analysis.overview.latest_bos,
        confirmed_choch=analysis.overview.latest_choch,
        relevant_swings=analysis.overview.relevant_swing_levels,
        active_order_blocks=analysis.overview.active_order_blocks,
        active_fair_value_gaps=analysis.overview.active_fair_value_gaps,
    )


def explain_risk(
    risk: RiskAssessmentResult | None,
) -> str:
    if risk is None:
        return (
            "No proposed setup was supplied; the deterministic risk engine "
            "has not validated an entry, stop-loss, or take-profit."
        )
    if risk.status == RiskStatus.VALID:
        details = []
        if risk.risk_reward_ratio is not None:
            details.append(f"Risk/reward is {risk.risk_reward_ratio:.4g}:1.")
        if risk.risk_percent is not None:
            details.append(f"Proposed risk is {risk.risk_percent:.4g}%.")
        return " ".join(
            [
                "Risk engine status is VALID; all configured checks passed.",
                *details,
            ]
        )
    reasons = " ".join(risk.rejection_reasons) or (
        "Required risk or instrument information is missing."
    )
    return f"Risk engine status is {risk.status.value}; it is authoritative. {reasons}"


def bias_is_directional(bias: AgentMarketBias) -> bool:
    return bias in {AgentMarketBias.BULLISH, AgentMarketBias.BEARISH}


def request_direction_matches_bias(
    risk: RiskAssessmentResult,
    bias: AgentMarketBias,
) -> bool:
    if risk.status != RiskStatus.VALID:
        return False
    if bias == AgentMarketBias.BULLISH:
        return risk.direction == TradeDirection.LONG
    if bias == AgentMarketBias.BEARISH:
        return risk.direction == TradeDirection.SHORT
    return False


def unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))
