from functools import lru_cache

from fastapi import HTTPException

from app.analysis.services.pipeline import MarketAnalysisPipeline
from app.analysis.services.multi_timeframe import MultiTimeframeAnalysisService
from app.analysis.services.smc_engine import SMCAnalysisEngine
from app.core.config import get_settings
from app.core.multi_timeframe_config import load_multi_timeframe_config
from app.core.project_config import load_smc_config, load_watchlist_config
from app.market_data.exceptions import ProviderUnavailableError
from app.market_data.providers.factory import create_market_data_provider
from app.market_data.providers.metatrader5 import MetaTrader5Provider
from app.market_data.services.historical import HistoricalMarketDataService
from app.scanner.service import ScannerService


@lru_cache
def get_analysis_pipeline() -> MarketAnalysisPipeline:
    settings = get_settings()
    try:
        provider = create_market_data_provider(settings.market_data_provider)
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc
    market_data = HistoricalMarketDataService(
        provider,
        cache_ttl_seconds=settings.market_data_cache_ttl_seconds,
        stale_after_seconds=settings.market_data_stale_seconds,
    )
    smc_config = load_smc_config().model_copy(
        update={"stale_after_seconds": settings.market_data_stale_seconds}
    )
    return MarketAnalysisPipeline(
        market_data,
        smc_engine=SMCAnalysisEngine(smc_config),
    )


@lru_cache
def get_scanner_service() -> ScannerService:
    return ScannerService(get_analysis_pipeline(), load_watchlist_config())


@lru_cache
def get_multi_timeframe_service() -> MultiTimeframeAnalysisService:
    pipeline = get_analysis_pipeline()
    return MultiTimeframeAnalysisService(
        market_data=pipeline.market_data,
        smc_engine=pipeline.smc_engine,
        config=load_multi_timeframe_config(),
    )


def get_mt5_provider() -> MetaTrader5Provider:
    settings = get_settings()
    if settings.market_data_provider != "mt5":
        raise HTTPException(
            status_code=503,
            detail="MT5 market data is disabled by configuration.",
        )
    return MetaTrader5Provider()
