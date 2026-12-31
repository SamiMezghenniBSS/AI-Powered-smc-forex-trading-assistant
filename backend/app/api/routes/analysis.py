from fastapi import APIRouter, Depends, HTTPException

from app.analysis.dependencies import get_analysis_pipeline, get_scanner_service
from app.analysis.schemas import PairAnalysisRequest, PairAnalysisResponse
from app.analysis.services.pipeline import MarketAnalysisPipeline
from app.database.scanner_repository import ScannerPersistenceError
from app.scanner.schemas import ManualAnalysisRequest, ManualAnalysisResponse
from app.scanner.service import ScannerDisabledError, ScannerService

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/pair", response_model=ManualAnalysisResponse)
async def analyze_pair(
    request: ManualAnalysisRequest,
    scanner: ScannerService = Depends(get_scanner_service),
) -> ManualAnalysisResponse:
    try:
        return await scanner.analyze_manually(
            symbol=request.symbol,
            timeframe_config=request.timeframe_config,
            analysis_parameters=request.analysis_parameters,
            as_of=request.as_of,
        )
    except ScannerDisabledError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/historical-pair", response_model=PairAnalysisResponse)
async def analyze_historical_pair(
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
