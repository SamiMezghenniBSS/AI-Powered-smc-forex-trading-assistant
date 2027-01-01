from functools import lru_cache

from app.analysis.dependencies import get_analysis_pipeline
from app.backtesting.service import HistoricalBacktestingService
from app.risk.dependencies import get_risk_management_engine


@lru_cache
def get_backtesting_service() -> HistoricalBacktestingService:
    pipeline = get_analysis_pipeline()
    return HistoricalBacktestingService(
        pipeline.market_data.provider,
        pipeline.smc_engine,
        get_risk_management_engine(),
    )
