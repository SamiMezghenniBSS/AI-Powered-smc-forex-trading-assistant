from fastapi import APIRouter, Depends, HTTPException, Query

from app.analysis.dependencies import get_scanner_service
from app.database.scanner_repository import ScannerPersistenceError
from app.scanner.controller import ScannerController
from app.scanner.dependencies import get_scanner_controller
from app.scanner.schemas import (
    ConfirmSetupRequest,
    ManualAnalysisRequest,
    ManualAnalysisResponse,
    ScanResponse,
    ScannerStatusResponse,
    SetupConfirmationResponse,
    SetupHistoryResponse,
    WatchlistEntry,
    WatchlistUpdateRequest,
)
from app.scanner.service import (
    ScannerDisabledError,
    ScannerService,
    SetupNotFoundError,
    SetupTransitionError,
    TimeframeConflictAcknowledgementRequired,
)

router = APIRouter(prefix="/scanner", tags=["scanner"])


@router.post("/start", response_model=ScannerStatusResponse)
async def start_scanner(
    controller: ScannerController = Depends(get_scanner_controller),
) -> ScannerStatusResponse:
    try:
        await controller.start()
        return controller.status(controller.scanner.active_setup_count())
    except ScannerDisabledError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/stop", response_model=ScannerStatusResponse)
async def stop_scanner(
    controller: ScannerController = Depends(get_scanner_controller),
) -> ScannerStatusResponse:
    await controller.stop()
    try:
        return controller.status(controller.scanner.active_setup_count())
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/status", response_model=ScannerStatusResponse)
async def scanner_status(
    controller: ScannerController = Depends(get_scanner_controller),
) -> ScannerStatusResponse:
    try:
        return controller.status(controller.scanner.active_setup_count())
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/watchlist", response_model=list[WatchlistEntry])
async def get_watchlist(
    scanner: ScannerService = Depends(get_scanner_service),
) -> list[WatchlistEntry]:
    try:
        return scanner.get_watchlist()
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.put("/watchlist", response_model=list[WatchlistEntry])
async def update_watchlist(
    request: WatchlistUpdateRequest,
    scanner: ScannerService = Depends(get_scanner_service),
) -> list[WatchlistEntry]:
    try:
        return scanner.update_watchlist(request.entries)
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/scan", response_model=ScanResponse)
async def scan_watchlist(
    controller: ScannerController = Depends(get_scanner_controller),
) -> ScanResponse:
    try:
        return await controller.trigger_scan()
    except ScannerDisabledError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/analyze", response_model=ManualAnalysisResponse)
async def analyze_manually(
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


@router.get("/results/latest", response_model=ScanResponse)
async def latest_scan_results(
    scanner: ScannerService = Depends(get_scanner_service),
) -> ScanResponse:
    try:
        result = scanner.latest_scan()
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="No scan results are available")
    return result


@router.get("/setups/history", response_model=SetupHistoryResponse)
async def setup_history(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    scanner: ScannerService = Depends(get_scanner_service),
) -> SetupHistoryResponse:
    try:
        setups = scanner.setup_history(limit, offset)
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return SetupHistoryResponse(setups=setups, limit=limit, offset=offset)


@router.post(
    "/setups/{setup_id}/confirm",
    response_model=SetupConfirmationResponse,
)
async def confirm_setup(
    setup_id: str,
    request: ConfirmSetupRequest,
    scanner: ScannerService = Depends(get_scanner_service),
) -> SetupConfirmationResponse:
    try:
        return await scanner.confirm_setup(
            setup_id=setup_id,
            proposal=request.proposal,
            acknowledge_timeframe_conflicts=request.acknowledge_timeframe_conflicts,
            approved=request.confirm,
        )
    except SetupNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (
        ScannerDisabledError,
        SetupTransitionError,
        TimeframeConflictAcknowledgementRequired,
    ) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ScannerPersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
