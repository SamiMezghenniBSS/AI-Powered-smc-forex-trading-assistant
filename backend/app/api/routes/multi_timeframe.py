from fastapi import APIRouter, Depends

from app.analysis.dependencies import get_multi_timeframe_service
from app.analysis.multi_timeframe_schemas import (
    MultiTimeframeAnalysis,
    MultiTimeframeRequest,
)
from app.analysis.services.multi_timeframe import MultiTimeframeAnalysisService

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/multi-timeframe", response_model=MultiTimeframeAnalysis)
async def analyze_multiple_timeframes(
    request: MultiTimeframeRequest,
    service: MultiTimeframeAnalysisService = Depends(get_multi_timeframe_service),
) -> MultiTimeframeAnalysis:
    return await service.analyze(request.symbol, request.as_of)
