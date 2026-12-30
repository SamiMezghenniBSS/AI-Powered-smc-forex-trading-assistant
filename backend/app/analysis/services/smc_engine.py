from collections.abc import Sequence
from datetime import datetime

from app.analysis.patterns.fair_value_gaps import detect_fair_value_gaps
from app.analysis.patterns.order_blocks import detect_order_blocks
from app.analysis.smc_schemas import (
    DetectionStatus,
    FairValueGapDetection,
    OrderBlockDetection,
    SMCAnalysisResult,
    SMCConfig,
    StructureBreakDetection,
    SwingDetection,
)
from app.analysis.structure.breaks import detect_structure_breaks
from app.analysis.structure.swings import detect_swings
from app.analysis.validation import validate_analysis_input
from app.market_data.models import OhlcCandle, TimeFrame
from app.market_data.symbols import normalize_mt5_symbol


class SMCAnalysisEngine:
    def __init__(self, config: SMCConfig | None = None) -> None:
        self.config = config or SMCConfig()

    def analyze(
        self,
        symbol: str,
        timeframe: TimeFrame,
        candles: Sequence[OhlcCandle],
        source: str,
        as_of: datetime,
    ) -> SMCAnalysisResult:
        normalized_symbol = normalize_mt5_symbol(symbol)
        ordered, normalized_source, cutoff = validate_analysis_input(
            candles,
            timeframe,
            source,
            as_of,
            normalized_symbol,
            self.config.stale_after_seconds,
        )
        swings = detect_swings(
            normalized_symbol,
            timeframe,
            ordered,
            normalized_source,
            cutoff,
            self.config.swings,
            self.config.stale_after_seconds,
        )
        breaks = detect_structure_breaks(
            normalized_symbol,
            timeframe,
            ordered,
            swings.swings,
            normalized_source,
            cutoff,
            self.config.stale_after_seconds,
        )
        order_blocks = detect_order_blocks(
            normalized_symbol,
            timeframe,
            ordered,
            breaks.events,
            normalized_source,
            cutoff,
            self.config.order_blocks,
            self.config.stale_after_seconds,
        )
        fair_value_gaps = detect_fair_value_gaps(
            normalized_symbol,
            timeframe,
            ordered,
            normalized_source,
            cutoff,
            self.config.stale_after_seconds,
        )
        status = combined_status(swings, breaks, order_blocks, fair_value_gaps)
        reasons = [
            result.reason
            for result in (swings, breaks, order_blocks, fair_value_gaps)
            if result.reason
        ]
        return SMCAnalysisResult(
            status=status,
            symbol=normalized_symbol,
            timeframe=timeframe,
            source=normalized_source,
            as_of=cutoff,
            swings=swings,
            structure_breaks=breaks,
            order_blocks=order_blocks,
            fair_value_gaps=fair_value_gaps,
            reason=" ".join(reasons) if status != DetectionStatus.CONFIRMED else None,
        )


def combined_status(
    swings: SwingDetection,
    breaks: StructureBreakDetection,
    order_blocks: OrderBlockDetection,
    fair_value_gaps: FairValueGapDetection,
) -> DetectionStatus:
    results = (swings, breaks, order_blocks, fair_value_gaps)
    if any(item.status == DetectionStatus.INSUFFICIENT_DATA for item in results):
        return DetectionStatus.INSUFFICIENT_DATA
    if any(item.status == DetectionStatus.CONFIRMED for item in results):
        return DetectionStatus.CONFIRMED
    if any(item.status == DetectionStatus.UNCONFIRMED for item in results):
        return DetectionStatus.UNCONFIRMED
    return DetectionStatus.NONE


def insufficient_analysis(
    symbol: str,
    timeframe: TimeFrame,
    source: str,
    as_of: datetime,
    reason: str,
    config: SMCConfig | None = None,
) -> SMCAnalysisResult:
    settings = config or SMCConfig()
    common = {
        "status": DetectionStatus.INSUFFICIENT_DATA,
        "symbol": normalize_mt5_symbol(symbol),
        "timeframe": timeframe,
        "source": source,
        "as_of": as_of,
        "reason": reason,
    }
    return SMCAnalysisResult(
        **common,
        swings=SwingDetection(
            **common,
            config=settings.swings,
            swings=[],
        ),
        structure_breaks=StructureBreakDetection(
            **common,
            initial_direction=None,
            events=[],
        ),
        order_blocks=OrderBlockDetection(
            **common,
            config=settings.order_blocks,
            candidates=[],
        ),
        fair_value_gaps=FairValueGapDetection(
            **common,
            gaps=[],
        ),
    )
