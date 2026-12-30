from datetime import timedelta

from app.market_data.models import TimeFrame

TIMEFRAME_SECONDS: dict[TimeFrame, int] = {
    TimeFrame.M5: 300,
    TimeFrame.M15: 900,
    TimeFrame.M30: 1800,
    TimeFrame.H1: 3600,
    TimeFrame.H4: 14400,
    TimeFrame.D1: 86400,
}


def timeframe_duration(timeframe: TimeFrame) -> timedelta:
    return timedelta(seconds=TIMEFRAME_SECONDS[timeframe])
