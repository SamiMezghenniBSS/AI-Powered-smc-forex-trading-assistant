---
name: multi-timeframe-analysis
description: Organize beginner Forex analysis across H4, H1, M15, and M5 while preserving each timeframe's closed-candle evidence and conflicts.
---

# Multi-timeframe analysis

## Scope and responsibilities

Use when structuring a multi-timeframe result for manual analysis or scanning.
This skill governs evidence composition, not data retrieval, calculation, or
trade recommendation.

## Technical definitions

- Project defaults are H4, H1, M15, M5, ordered from higher to lower timeframe.
- Keep each timeframe's structure, patterns, latest closed-candle timestamp,
  provider, and data-quality status separate.
- Higher-timeframe context may be compared with lower-timeframe evidence; it
  does not overwrite or manufacture lower-timeframe events.
- Agreement is confluence only when each input independently satisfies its
  deterministic rule. Disagreement is a conflict to report.

## Validation rules

- Confirm symbol and timeframe identity, UTC timestamp, closed-candle status,
  and data availability for every layer.
- Do not align candles by array index alone; compare actual timestamps.
- Do not silently substitute a missing timeframe or use a forming candle.
- Return partial/incomplete analysis when a required layer is unavailable.
- Keep manual and automatic scanning call paths on the same analysis service.

## Example

If H4 structure is bullish and M15 has no confirmed break, report bullish H4
context and “no confirmed M15 trigger.” Do not infer an M15 BOS from H4 data.
