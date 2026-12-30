import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.analysis.dependencies import get_scanner_service
from app.api.errors import register_exception_handlers
from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.scanner.runner import ScheduledScanner

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    scanner_task: asyncio.Task[None] | None = None
    stop_event: asyncio.Event | None = None
    if settings.market_data_provider == "mt5":
        scanner = get_scanner_service()
        if scanner.config.scanner.enabled:
            stop_event = asyncio.Event()
            runner = ScheduledScanner(
                scanner,
                interval_minutes=scanner.config.scanner.interval_minutes,
            )
            scanner_task = asyncio.create_task(
                runner.run(stop_event),
                name="watchlist-scanner",
            )
    try:
        yield
    finally:
        if stop_event is not None:
            stop_event.set()
        if scanner_task is not None:
            await scanner_task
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
