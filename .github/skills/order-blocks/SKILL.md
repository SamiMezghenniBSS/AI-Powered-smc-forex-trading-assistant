---
name: order-blocks
description: Model beginner basic order-block candidates as auditable candle zones tied to a confirmed structural break.
---

# Basic order-block candidates

## Scope and responsibilities

Use this skill for the simple beginner candidate definition only. The result is
a price zone derived from supplied candles, not a claim about institutional
orders, intent, or guaranteed support/resistance.

## Technical definition

- A bullish candidate is the last bearish (close below open) candle immediately
  preceding the impulse sequence that produces a confirmed bullish BOS.
- A bearish candidate is the last bullish (close above open) candle immediately
  preceding the sequence that produces a confirmed bearish BOS.
- Define the search window and zone boundary (full candle range or body) as
  explicit configuration. Do not switch boundaries silently.
- A doji or missing/ambiguous preceding candle does not meet this definition.

## Validation rules

- Require a confirmed, closed-candle BOS and validated candles from one symbol
  and timeframe.
- Record the candidate candle, BOS candle, zone-boundary convention, and
  confirmation time.
- Never label the zone confirmed before the BOS candle closes.
- A later close through a configured invalidation boundary changes status; it
  does not erase historical evidence.
- Do not claim mitigation, institutional activity, or predictive performance.

## Example

When a closed bullish BOS follows a clear sequence and the configured
immediately preceding opposite candle is bearish, emit a bullish
`order_block_candidate` with its timestamp and range. If the candle is a doji,
emit no candidate and state why.
