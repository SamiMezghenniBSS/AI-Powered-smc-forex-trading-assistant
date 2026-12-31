import asyncio
import logging
from datetime import datetime, timezone

from app.scanner.service import ScannerService
from app.scanner.schemas import ScanResponse

logger = logging.getLogger(__name__)


class ScheduledScanner:
    def __init__(self, scanner: ScannerService, interval_minutes: int) -> None:
        if interval_minutes < 1:
            raise ValueError("interval_minutes must be at least one")
        self.scanner = scanner
        self.interval_seconds = interval_minutes * 60
        self.last_started_at: datetime | None = None
        self.last_completed_at: datetime | None = None
        self.last_error: str | None = None
        self.completed_scans = 0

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

            self.last_started_at = datetime.now(timezone.utc)
            try:
                result = await self.scanner.scan_once()
            except Exception as exc:
                self.last_error = str(exc)
                logger.exception("Scheduled watchlist scan failed")
                continue

            self.record_completion(result)
            logger.info(
                "Scheduled watchlist scan finished: status=%s pairs=%d",
                result.status.value,
                len(result.results),
            )

    def record_completion(self, result: ScanResponse) -> None:
        self.last_completed_at = result.completed_at
        failures = [
            f"{item.symbol}: {item.error}"
            for item in result.results
            if item.error is not None
        ]
        self.last_error = "; ".join(failures) if failures else None
        self.completed_scans += 1
