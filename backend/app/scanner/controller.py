import asyncio
from datetime import datetime, timezone

from app.scanner.runner import ScheduledScanner
from app.scanner.schemas import ScanResponse, ScannerStatusResponse
from app.scanner.service import ScannerDisabledError, ScannerService


class ScannerController:
    def __init__(self, scanner: ScannerService) -> None:
        self.scanner = scanner
        self.runner = ScheduledScanner(
            scanner,
            interval_minutes=scanner.config.scanner.interval_minutes,
        )
        self._task: asyncio.Task[None] | None = None
        self._stop_event: asyncio.Event | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if not self.scanner.config.scanner.enabled:
            raise ScannerDisabledError("Automatic scanning is disabled by configuration")
        if self.running:
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(
            self.runner.run(self._stop_event),
            name="watchlist-scanner",
        )

    async def stop(self) -> None:
        if self._stop_event is None or self._task is None:
            return
        self._stop_event.set()
        await self._task
        self._task = None
        self._stop_event = None

    async def trigger_scan(self) -> ScanResponse:
        self.runner.last_started_at = datetime.now(timezone.utc)
        try:
            result = await self.scanner.scan_once()
        except Exception as exc:
            self.runner.last_error = str(exc)
            raise
        self.runner.record_completion(result)
        return result

    def status(self, active_setups: int) -> ScannerStatusResponse:
        return ScannerStatusResponse(
            enabled=self.scanner.config.scanner.enabled,
            running=self.running,
            interval_minutes=self.scanner.config.scanner.interval_minutes,
            last_started_at=self.runner.last_started_at,
            last_completed_at=self.runner.last_completed_at,
            last_error=self.runner.last_error,
            completed_scans=self.runner.completed_scans,
            active_setups=active_setups,
        )
