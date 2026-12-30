from asyncio import Event, run, wait_for, create_task
from datetime import datetime, timezone

from app.analysis.schemas import AnalysisStatus, ScanResponse
from app.scanner.runner import ScheduledScanner


class RecordingScanner:
    def __init__(self) -> None:
        self.called = Event()

    async def scan_once(self):
        self.called.set()
        return ScanResponse(
            status=AnalysisStatus.INCOMPLETE,
            scanned_at=datetime.now(timezone.utc),
            results=[],
        )


def test_scheduled_scanner_runs_after_interval_and_stops() -> None:
    async def exercise() -> None:
        scanner = RecordingScanner()
        runner = ScheduledScanner(scanner, interval_minutes=1)
        runner.interval_seconds = 0.01
        stop_event = Event()
        task = create_task(runner.run(stop_event))

        await wait_for(scanner.called.wait(), timeout=1)
        stop_event.set()
        await wait_for(task, timeout=1)

    run(exercise())
