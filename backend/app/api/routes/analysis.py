from fastapi import APIRouter, Depends

from app.analysis.dependencies import get_analysis_pipeline
from app.analysis.schemas import PairAnalysisRequest, PairAnalysisResponse
from app.analysis.services.pipeline import MarketAnalysisPipeline

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/pair", response_model=PairAnalysisResponse)
async def analyze_pair(
    request: PairAnalysisRequest,
    pipeline: MarketAnalysisPipeline = Depends(get_analysis_pipeline),
) -> PairAnalysisResponse:
    return await pipeline.analyze_pair(
        symbol=request.symbol,
        timeframes=request.timeframes,
        start=request.start,
        end=request.end,
        limit=request.limit,
    )
