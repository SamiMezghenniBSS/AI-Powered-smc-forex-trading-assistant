from fastapi import APIRouter, Depends, HTTPException

from app.analysis.dependencies import get_scanner_service
from app.analysis.multi_timeframe_schemas import (
    MultiTimeframeAnalysis,
    MultiTimeframeRequest,
)
from app.database.scanner_repository import ScannerPersistenceError
from app.scanner.service import ScannerDisabledError, ScannerService

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/multi-timeframe", response_model=MultiTimeframeAnalysis)
async def analyze_multiple_timeframes(
    request: MultiTimeframeRequest,
    scanner: ScannerService = Depends(get_scanner_service),
) -> MultiTimeframeAnalysis:
    try:
        response = await scanner.analyze_manually(
            symbol=request.symbol,
            timeframe_config=request.timeframe_config,
            analysis_parameters=request.analysis_parameters,
            as_of=request.as_of,
        )
    except ScannerDisabledError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return response.analysis
