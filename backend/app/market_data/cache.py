from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.market_data.models import OhlcCandle, TimeFrame


@dataclass(frozen=True)
class CacheEntry:
    candles: tuple[OhlcCandle, ...]
    expires_at: datetime


class InMemoryHistoricalCache:
    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)
        self._entries: dict[tuple[str, str, datetime, datetime, Optional[int]], CacheEntry] = {}

    def get(
        self,
        provider_name: str,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: Optional[int],
    ) -> Optional[list[OhlcCandle]]:
        key = (
            provider_name,
            f"{symbol}:{timeframe.value}",
            start.astimezone(timezone.utc),
            end.astimezone(timezone.utc),
            limit,
        )
        entry = self._entries.get(key)
        if entry is None:
            return None
        if datetime.now(timezone.utc) >= entry.expires_at:
            del self._entries[key]
            return None
        return list(entry.candles)

    def set(
        self,
        provider_name: str,
        symbol: str,
        timeframe: TimeFrame,
        start: datetime,
        end: datetime,
        limit: Optional[int],
        candles: list[OhlcCandle],
    ) -> None:
        key = (
            provider_name,
            f"{symbol}:{timeframe.value}",
            start.astimezone(timezone.utc),
            end.astimezone(timezone.utc),
            limit,
        )
        self._entries[key] = CacheEntry(
            candles=tuple(candles),
            expires_at=datetime.now(timezone.utc) + self._ttl,
        )

    def clear(self) -> None:
        self._entries.clear()
