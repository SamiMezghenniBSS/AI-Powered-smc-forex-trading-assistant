from fastapi import APIRouter, Depends, HTTPException

from app.agent.dependencies import get_agent_analysis_service
from app.agent.providers.errors import (
    LLMConfigurationError,
    LLMProviderError,
    LLMResponseError,
    LLMTimeoutError,
)
from app.agent.schemas import AgentAnalysisRequest, AgentAnalysisResponse
from app.agent.services.analysis import AgentAnalysisService
from app.market_data.exceptions import InvalidMarketDataError

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/analyze", response_model=AgentAnalysisResponse)
async def analyze_market(
    request: AgentAnalysisRequest,
    service: AgentAnalysisService = Depends(get_agent_analysis_service),
) -> AgentAnalysisResponse:
    try:
        return await service.analyze(request)
    except InvalidMarketDataError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except LLMResponseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
