---
name: fair-value-gaps
description: Detect beginner three-candle Fair Value Gaps from validated, fully closed OHLC candles without inventing fill or imbalance claims.
---

# Three-candle Fair Value Gaps

## Scope and responsibilities

Use for basic three-candle price-range non-overlap only. Detection is
deterministic Python work; an LLM may explain a supplied result but must not
derive the zone itself.

## Technical definitions

For sequential candles `A`, `B`, and `C`, all closed and same-symbol/timeframe:

- Bullish gap exists when `A.high < C.low`; zone is `[A.high, C.low]`.
- Bearish gap exists when `A.low > C.high`; zone is `[C.high, A.low]`.
- Candle `B` is the middle candle in the sequence; it does not alter the
  boundary comparison.
- Equality means no gap. Do not add an unrequested minimum-size filter.

## Validation rules

- Verify strict timestamp order, expected candle spacing, valid OHLC, and
  closed status for all three candles.
- Store the three source timestamps, direction, zone boundaries, symbol,
  timeframe, and confirmation time.
- Missing candles break the sequence; do not interpolate them.
- Track any later zone interaction separately from initial detection. Do not
  claim that an FVG must fill or that a touch predicts price direction.

## Example

For `A.high=1.1010` and `C.low=1.1014`, the bullish zone is
`[1.1010, 1.1014]`. If `C.low=1.1010`, strict inequality fails and no bullish
gap is emitted.
