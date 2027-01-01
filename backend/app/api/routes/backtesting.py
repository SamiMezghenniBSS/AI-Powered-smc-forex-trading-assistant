from fastapi import APIRouter, Depends, HTTPException

from app.backtesting.dependencies import get_backtesting_service
from app.backtesting.schemas import BacktestReport, BacktestRequest
from app.backtesting.service import HistoricalBacktestingService
from app.market_data.exceptions import InvalidMarketDataError, ProviderUnavailableError

router = APIRouter(prefix="/backtesting", tags=["backtesting"])


@router.post("/run", response_model=BacktestReport)
async def run_historical_backtest(
    request: BacktestRequest,
    service: HistoricalBacktestingService = Depends(get_backtesting_service),
) -> BacktestReport:
    try:
        return await service.run(request)
    except ProviderUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except InvalidMarketDataError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/reports/{report_id}", response_model=BacktestReport)
async def get_backtest_report(
    report_id: str,
    service: HistoricalBacktestingService = Depends(get_backtesting_service),
) -> BacktestReport:
    report = await service.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Backtest report was not found.")
    return report
