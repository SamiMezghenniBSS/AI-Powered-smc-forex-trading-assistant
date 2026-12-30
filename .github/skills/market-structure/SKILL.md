---
name: market-structure
description: Design and validate deterministic beginner swing and trend-structure rules from closed OHLC candles in the Python analysis engine.
---

# Beginner market structure

## Scope and responsibilities

Use for swing-pivot and directional-structure implementation. Keep all
calculations in Python and return structured results for any later AI
explanation. This skill does not authorize indicators, market-data fabrication,
or advanced SMC concepts.

## Technical definitions

- A swing high is a candle high strictly greater than the highs of the
  configured number of neighboring candles to its left and right.
- A swing low is a candle low strictly less than the lows of those neighbors.
- A pivot is confirmed only when every right-hand confirmation candle has
  closed. It must not be backdated as if known at the pivot close.
- A simple bullish sequence is higher highs and higher lows; a bearish
  sequence is lower lows and lower highs. Mixed/insufficient sequences are
  neutral or undetermined, not forced into a trend.
- Swing lookback is a documented configuration, not an implicit market fact.

## Validation rules

- Sort by timestamp and reject duplicates or invalid OHLC relationships before
  calculating pivots.
- Require a complete left and right window; edge candles are unconfirmed.
- Include pivot timestamp, confirmation timestamp, source candle identity, and
  rule parameters in each result.
- Do not use any candle later than the confirmation time in the result visible
  at that time; test this to prevent look-ahead bias.
- Treat equal highs/lows consistently as non-strict or ambiguous according to
  an explicit tested rule; do not invent tie-break behavior.

## Example

With a two-candle window, a candidate high at index `i` becomes confirmed only
after candles `i+1` and `i+2` have both closed and its high exceeds both
neighbors on each side. Until then emit no confirmed swing.
