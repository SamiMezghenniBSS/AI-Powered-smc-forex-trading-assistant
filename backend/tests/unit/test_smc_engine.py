from datetime import datetime, timedelta, timezone

import pytest

from app.analysis.patterns.fair_value_gaps import detect_fair_value_gaps
from app.analysis.patterns.order_blocks import detect_order_blocks
from app.analysis.smc_schemas import (
    DetectionStatus,
    GapStatus,
    OrderBlockConfig,
    OrderBlockStatus,
    SwingConfig,
    SwingType,
    ZoneBoundary,
)
from app.analysis.services.smc_engine import SMCAnalysisEngine
from app.analysis.structure.breaks import detect_structure_breaks
from app.analysis.structure.swings import detect_swings
from app.market_data.exceptions import InvalidMarketDataError
from app.market_data.models import OhlcCandle, TimeFrame

START = datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc)
INTERVAL = timedelta(minutes=5)


def candle(
    index: int,
    open_price: float,
    high: float,
    low: float,
    close: float,
) -> OhlcCandle:
    return OhlcCandle(
        symbol="EURUSD",
        timeframe=TimeFrame.M5,
        timestamp=START + index * INTERVAL,
        open=open_price,
        high=high,
        low=low,
        close=close,
        volume=10,
    )


def up_structure(
    *,
    break_close: float | None = None,
    choch: bool = False,
) -> list[OhlcCandle]:
    candles = [
        candle(0, 1.100, 1.102, 1.099, 1.101),
        candle(1, 1.102, 1.106, 1.100, 1.104),
        candle(2, 1.100, 1.103, 1.095, 1.101),
        candle(3, 1.102, 1.109, 1.098, 1.106),
        candle(4, 1.099, 1.104, 1.097, 1.100),
        candle(5, 1.106, 1.108, 1.100, 1.105),
        candle(
            6,
            1.105,
            max(1.112, break_close or 1.108),
            1.100,
            break_close or 1.111,
        ),
        candle(
            7,
            1.110,
            1.113 if not choch else 1.112,
            1.094 if choch else 1.104,
            1.096 if choch else 1.108,
        ),
    ]
    return candles


def swings_for(candles: list[OhlcCandle]):
    return detect_swings(
        "EURUSD",
        TimeFrame.M5,
        candles,
        "fixture",
        candles[-1].timestamp + INTERVAL,
        SwingConfig(left_bars=1, right_bars=1),
    )


def test_swings_confirm_after_configured_right_candles_and_do_not_look_ahead() -> None:
    candles = [
        candle(0, 1.100, 1.102, 1.099, 1.101),
        candle(1, 1.102, 1.106, 1.100, 1.104),
    ]
    insufficient = detect_swings(
        "EURUSD",
        TimeFrame.M5,
        candles,
        "broker",
        candles[-1].timestamp + INTERVAL,
        SwingConfig(left_bars=1, right_bars=1),
    )
    assert insufficient.status == DetectionStatus.INSUFFICIENT_DATA
    assert insufficient.swings == []

    completed = candles + [candle(2, 1.100, 1.103, 1.095, 1.101)]
    result = detect_swings(
        "EURUSD",
        TimeFrame.M5,
        completed,
        "broker",
        completed[-1].timestamp + INTERVAL,
        SwingConfig(left_bars=1, right_bars=1),
    )

    high = next(swing for swing in result.swings if swing.type == SwingType.HIGH)
    assert high.timestamp == candles[1].timestamp
    assert high.confirmation_timestamp == completed[2].timestamp + INTERVAL
    assert high.source == "broker"


def test_swings_use_strict_comparisons_and_leave_equal_extremes_unconfirmed() -> None:
    candles = [
        candle(0, 1.100, 1.102, 1.099, 1.101),
        candle(1, 1.101, 1.106, 1.100, 1.104),
        candle(2, 1.102, 1.106, 1.101, 1.103),
    ]
    result = detect_swings(
        "EURUSD",
        TimeFrame.M5,
        candles,
        "fixture",
        candles[-1].timestamp + INTERVAL,
        SwingConfig(left_bars=1, right_bars=1),
    )
    assert result.status == DetectionStatus.NONE
    assert result.swings == []


def test_bullish_bos_is_a_close_crossing_once_and_wick_only_is_not_a_break() -> None:
    candles = up_structure()
    swings = swings_for(candles)
    result = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings.swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    events = [event for event in result.events if event.type.value == "BOS"]

    assert len(events) == 1
    assert events[0].direction.value == "BULLISH"
    assert events[0].candle_timestamp == candles[6].timestamp
    assert events[0].confirmation_timestamp == candles[6].timestamp + INTERVAL

    wick_only = up_structure(break_close=1.108)
    wick_only[6] = candle(6, 1.105, 1.112, 1.100, 1.108)
    no_break = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        wick_only,
        swings_for(wick_only).swings,
        "fixture",
        wick_only[-1].timestamp + INTERVAL,
    )
    assert not any(event.type.value == "BOS" for event in no_break.events)

    equal_close = up_structure(break_close=1.109)
    equal_close[6] = candle(6, 1.105, 1.112, 1.100, 1.109)
    equal_result = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        equal_close,
        swings_for(equal_close).swings,
        "fixture",
        equal_close[-1].timestamp + INTERVAL,
    )
    assert not any(event.type.value == "BOS" for event in equal_result.events)


def bearish_structure(*, break_close: float = 1.985, choch: bool = False):
    candles = [
        candle(0, 2.000, 2.002, 1.998, 2.001),
        candle(1, 2.002, 2.010, 1.999, 2.004),
        candle(2, 1.999, 2.005, 1.990, 2.001),
        candle(3, 2.002, 2.008, 1.995, 2.006),
        candle(4, 1.999, 2.004, 1.988, 2.000),
        candle(5, 2.000, 2.005, 1.995, 2.002),
        candle(6, 2.000, 2.003, 1.982, break_close),
        candle(
            7,
            1.985,
            2.009 if choch else 2.001,
            1.980,
            2.009 if choch else 1.990,
        ),
    ]
    return candles


def test_bearish_bos_and_bearish_structure_choch() -> None:
    candles = bearish_structure()
    swings = swings_for(candles)
    result = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings.swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    bearish_bos = [
        event
        for event in result.events
        if event.type.value == "BOS" and event.direction.value == "BEARISH"
    ]
    assert len(bearish_bos) == 1
    assert bearish_bos[0].reference_swing.type == SwingType.LOW

    reversal = bearish_structure(choch=True)
    choch_result = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        reversal,
        swings_for(reversal).swings,
        "fixture",
        reversal[-1].timestamp + INTERVAL,
    )
    choch_events = [event for event in choch_result.events if event.type.value == "CHOCH"]
    assert len(choch_events) == 1
    assert choch_events[0].direction.value == "BULLISH"
    assert choch_events[0].reference_swing.type == SwingType.HIGH


def test_bullish_structure_choch_breaks_protected_low_once() -> None:
    candles = up_structure(choch=True)
    result = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings_for(candles).swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    choch_events = [event for event in result.events if event.type.value == "CHOCH"]

    assert len(choch_events) == 1
    assert choch_events[0].direction.value == "BEARISH"
    assert choch_events[0].reference_swing.type == SwingType.LOW
    assert choch_events[0].confirmation_timestamp == candles[7].timestamp + INTERVAL


def test_same_swing_level_cannot_emit_duplicate_bos_after_recross() -> None:
    candles = up_structure()
    candles.append(candle(8, 1.108, 1.113, 1.107, 1.111))
    result = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings_for(candles).swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    bos_events = [event for event in result.events if event.type.value == "BOS"]
    assert len(bos_events) == 1


def test_structure_breaks_without_aligned_direction_are_unconfirmed() -> None:
    candles = [
        candle(0, 1.100, 1.102, 1.099, 1.101),
        candle(1, 1.102, 1.106, 1.100, 1.104),
        candle(2, 1.100, 1.103, 1.095, 1.101),
        candle(3, 1.102, 1.104, 1.098, 1.103),
        candle(4, 1.099, 1.103, 1.097, 1.100),
        candle(5, 1.101, 1.102, 1.100, 1.101),
        candle(6, 1.101, 1.102, 1.100, 1.101),
    ]
    swings = swings_for(candles)
    result = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings.swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    assert result.status == DetectionStatus.UNCONFIRMED
    assert result.events == []


def test_order_block_is_only_emitted_for_bos_and_tracks_mitigation() -> None:
    candles = up_structure()
    swings = swings_for(candles)
    breaks = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings.swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    candidates = detect_order_blocks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        breaks.events,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )

    assert len(candidates.candidates) == 1
    assert candidates.candidates[0].candidate_timestamp == candles[5].timestamp
    assert candidates.candidates[0].linked_break_id == breaks.events[0].id
    assert candidates.candidates[0].status == OrderBlockStatus.MITIGATED


def test_order_block_uses_configured_body_zone_and_skips_no_bos() -> None:
    candles = up_structure()
    swings = swings_for(candles)
    breaks = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings.swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    body = detect_order_blocks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        breaks.events,
        "fixture",
        candles[-1].timestamp + INTERVAL,
        config=OrderBlockConfig(zone_boundary=ZoneBoundary.BODY),
    )
    assert body.candidates[0].zone_boundary == ZoneBoundary.BODY
    assert body.candidates[0].lower_bound == min(candles[5].open, candles[5].close)
    assert not detect_order_blocks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        [],
        "fixture",
        candles[-1].timestamp + INTERVAL,
    ).candidates


def test_bearish_bos_creates_bearish_order_block_candidate() -> None:
    candles = bearish_structure()
    breaks = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings_for(candles).swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    blocks = detect_order_blocks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        breaks.events,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    assert len(blocks.candidates) == 1
    assert blocks.candidates[0].direction.value == "BEARISH"
    assert blocks.candidates[0].candidate_timestamp == candles[5].timestamp


def test_order_block_is_not_created_from_every_opposite_candle() -> None:
    candles = up_structure()
    candles[5] = candle(5, 1.103, 1.108, 1.100, 1.107)
    candles[6] = candle(6, 1.107, 1.112, 1.100, 1.111)
    breaks = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings_for(candles).swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    blocks = detect_order_blocks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        breaks.events,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    assert not blocks.candidates


def test_order_block_close_through_invalidates_candidate() -> None:
    candles = up_structure(choch=True)
    breaks = detect_structure_breaks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        swings_for(candles).swings,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    blocks = detect_order_blocks(
        "EURUSD",
        TimeFrame.M5,
        candles,
        breaks.events,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    assert blocks.candidates[0].status == OrderBlockStatus.INVALIDATED


def test_bullish_and_bearish_fvgs_and_strict_equality() -> None:
    bullish = [
        candle(0, 1.100, 1.102, 1.099, 1.101),
        candle(1, 1.101, 1.105, 1.100, 1.104),
        candle(2, 1.104, 1.106, 1.103, 1.105),
    ]
    detected = detect_fair_value_gaps(
        "EURUSD",
        TimeFrame.M5,
        bullish,
        "broker",
        bullish[-1].timestamp + INTERVAL,
    )
    assert detected.status == DetectionStatus.CONFIRMED
    assert detected.gaps[0].direction.value == "BULLISH"
    assert (detected.gaps[0].lower_bound, detected.gaps[0].upper_bound) == (1.102, 1.103)

    bearish = [
        candle(0, 1.104, 1.105, 1.102, 1.103),
        candle(1, 1.103, 1.104, 1.099, 1.100),
        candle(2, 1.100, 1.101, 1.098, 1.099),
    ]
    bearish_result = detect_fair_value_gaps(
        "EURUSD",
        TimeFrame.M5,
        bearish,
        "broker",
        bearish[-1].timestamp + INTERVAL,
    )
    assert bearish_result.gaps[0].direction.value == "BEARISH"

    equal = [
        candle(0, 1.100, 1.102, 1.099, 1.101),
        candle(1, 1.101, 1.105, 1.100, 1.104),
        candle(2, 1.104, 1.106, 1.102, 1.105),
    ]
    equal_result = detect_fair_value_gaps(
        "EURUSD",
        TimeFrame.M5,
        equal,
        "broker",
        equal[-1].timestamp + INTERVAL,
    )
    assert equal_result.status == DetectionStatus.NONE


@pytest.mark.parametrize(
    ("later_low", "later_close", "expected"),
    [
        (1.1025, 1.104, GapStatus.PARTIALLY_FILLED),
        (1.102, 1.1025, GapStatus.FULLY_FILLED),
        (1.101, 1.1015, GapStatus.INVALIDATED),
    ],
)
def test_fvg_fill_and_invalidation_states(
    later_low: float,
    later_close: float,
    expected: GapStatus,
) -> None:
    candles = [
        candle(0, 1.100, 1.102, 1.099, 1.101),
        candle(1, 1.101, 1.105, 1.100, 1.104),
        candle(2, 1.104, 1.106, 1.103, 1.105),
        candle(3, 1.104, 1.106, later_low, later_close),
    ]
    result = detect_fair_value_gaps(
        "EURUSD",
        TimeFrame.M5,
        candles,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    assert result.gaps[0].status == expected


@pytest.mark.parametrize(
    ("later_high", "later_close", "expected"),
    [
        (1.1015, 1.1005, GapStatus.PARTIALLY_FILLED),
        (1.102, 1.1015, GapStatus.FULLY_FILLED),
        (1.103, 1.1025, GapStatus.INVALIDATED),
    ],
)
def test_bearish_fvg_fill_and_invalidation_states(
    later_high: float,
    later_close: float,
    expected: GapStatus,
) -> None:
    candles = [
        candle(0, 1.104, 1.105, 1.102, 1.103),
        candle(1, 1.103, 1.104, 1.099, 1.100),
        candle(2, 1.100, 1.101, 1.098, 1.099),
        candle(3, 1.100, later_high, 1.098, later_close),
    ]
    result = detect_fair_value_gaps(
        "EURUSD",
        TimeFrame.M5,
        candles,
        "fixture",
        candles[-1].timestamp + INTERVAL,
    )
    assert result.gaps[0].status == expected


def test_engine_rejects_open_candles_and_gaps_without_fabrication() -> None:
    candles = up_structure()
    with pytest.raises(InvalidMarketDataError, match="closed at the analysis cutoff"):
        SMCAnalysisEngine().analyze(
            "EURUSD",
            TimeFrame.M5,
            candles,
            "fixture",
            candles[-1].timestamp + INTERVAL - timedelta(seconds=1),
        )

    missing = candles[:2] + candles[3:]
    with pytest.raises(InvalidMarketDataError, match="Missing 1 expected candle"):
        SMCAnalysisEngine().analyze(
            "EURUSD",
            TimeFrame.M5,
            missing,
            "fixture",
            missing[-1].timestamp + INTERVAL,
        )


def test_engine_rejects_stale_candle_evidence() -> None:
    candles = up_structure()
    stale_cutoff = candles[-1].timestamp + INTERVAL + timedelta(
        minutes=10,
        seconds=1,
    )
    with pytest.raises(InvalidMarketDataError, match="stale"):
        SMCAnalysisEngine().analyze(
            "EURUSD",
            TimeFrame.M5,
            candles,
            "fixture",
            stale_cutoff,
        )
