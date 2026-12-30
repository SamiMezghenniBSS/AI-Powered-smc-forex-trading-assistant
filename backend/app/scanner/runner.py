import asyncio
import logging

from app.scanner.service import ScannerService

logger = logging.getLogger(__name__)


class ScheduledScanner:
    def __init__(self, scanner: ScannerService, interval_minutes: int) -> None:
        if interval_minutes < 1:
            raise ValueError("interval_minutes must be at least one")
        self.scanner = scanner
        self.interval_seconds = interval_minutes * 60

    async def run(self, stop_event: asyncio.Event) -> None:
        while not stop_event.is_set():
            try:
                await asyncio.wait_for(
                    stop_event.wait(),
                    timeout=self.interval_seconds,
                )
                return
            except asyncio.TimeoutError:
                pass

            try:
                result = await self.scanner.scan_once()
            except Exception:
                logger.exception("Scheduled watchlist scan failed")
                continue

            logger.info(
                "Scheduled watchlist scan finished: status=%s pairs=%d",
                result.status.value,
                len(result.results),
            )
