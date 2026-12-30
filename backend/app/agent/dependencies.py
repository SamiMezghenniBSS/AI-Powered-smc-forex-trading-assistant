from functools import lru_cache

from app.agent.providers.factory import create_llm_provider
from app.agent.services.analysis import AgentAnalysisService
from app.analysis.dependencies import get_multi_timeframe_service
from app.core.config import get_settings
from app.risk.dependencies import get_risk_management_engine


@lru_cache
def get_agent_analysis_service() -> AgentAnalysisService:
    settings = get_settings()
    return AgentAnalysisService(
        multi_timeframe=get_multi_timeframe_service(),
        risk_engine=get_risk_management_engine(),
        provider=create_llm_provider(settings),
        timeout_seconds=settings.llm_timeout_seconds,
    )
