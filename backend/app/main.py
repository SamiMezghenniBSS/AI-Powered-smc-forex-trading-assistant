import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.analysis.dependencies import get_scanner_service
from app.api.errors import register_exception_handlers
from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.scanner.controller import ScannerController

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    scanner_controller: ScannerController | None = None
    if settings.market_data_provider == "mt5":
        scanner = get_scanner_service()
        scanner_controller = ScannerController(scanner)
        application.state.scanner_controller = scanner_controller
        if scanner.config.scanner.enabled:
            await scanner_controller.start()
    else:
        application.state.scanner_controller = None
    try:
        yield
    finally:
        if scanner_controller is not None:
            await scanner_controller.stop()
        logger.info("Stopping %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)
register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_v1_prefix)
