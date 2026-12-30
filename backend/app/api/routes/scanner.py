from fastapi import APIRouter, Depends, HTTPException

from app.analysis.schemas import ScanRequest, ScanResponse
from app.scanner.service import ScannerDisabledError, ScannerService
from app.analysis.dependencies import get_scanner_service

router = APIRouter(prefix="/scanner", tags=["scanner"])


@router.post("/scan", response_model=ScanResponse)
async def scan_watchlist(
    request: ScanRequest,
    scanner: ScannerService = Depends(get_scanner_service),
) -> ScanResponse:
    try:
        return await scanner.scan_once(request.limit_per_timeframe)
    except ScannerDisabledError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
