from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from app.analysis.schemas import AnalysisStatus, PairAnalysisResponse, ScanResponse
from app.analysis.services.pipeline import MarketAnalysisPipeline
from app.core.project_config import WatchlistConfig
from app.market_data.timeframes import timeframe_duration


class ScannerDisabledError(Exception):
    """Raised when watchlist scanning is disabled by project configuration."""


class ScannerService:
    def __init__(
        self,
        pipeline: MarketAnalysisPipeline,
        config: WatchlistConfig,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.pipeline = pipeline
        self.config = config
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    async def scan_once(self, limit_per_timeframe: int = 200) -> ScanResponse:
        if not self.config.scanner.enabled:
            raise ScannerDisabledError(
                "Automatic scanning is disabled by configuration"
            )
        if limit_per_timeframe < 1:
            raise ValueError("limit_per_timeframe must be greater than zero")

        scanned_at = self._clock()
        if scanned_at.tzinfo is None:
            scanned_at = scanned_at.replace(tzinfo=timezone.utc)
        else:
            scanned_at = scanned_at.astimezone(timezone.utc)
        lookback = max(
            timeframe_duration(timeframe)
            for timeframe in self.config.timeframes
        ) * (limit_per_timeframe + 1)
        start = scanned_at - lookback
        results: list[PairAnalysisResponse] = []

        for symbol in self.config.watchlist:
            results.append(
                await self.pipeline.analyze_pair(
                    symbol=symbol,
                    timeframes=self.config.timeframes,
                    start=start,
                    end=scanned_at,
                    limit=limit_per_timeframe,
                )
            )

        status = (
            AnalysisStatus.COMPLETE
            if results
            and all(result.status == AnalysisStatus.COMPLETE for result in results)
            else AnalysisStatus.INCOMPLETE
        )
        return ScanResponse(status=status, scanned_at=scanned_at, results=results)
