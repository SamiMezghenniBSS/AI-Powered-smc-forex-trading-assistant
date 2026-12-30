---
name: bos-choch
description: Implement or explain beginner Break of Structure and Change of Character using confirmed swings and closed-candle closes.
---

# BOS and CHOCH

## Scope and responsibilities

Use this skill for deterministic structural-break classification after market
structure is available. It defines events only; it does not fetch prices,
compute indicators, or recommend trades.

## Technical definitions

- **Bullish BOS:** a closed candle closes strictly above the relevant confirmed
  swing high while the established structure is bullish.
- **Bearish BOS:** a closed candle closes strictly below the relevant confirmed
  swing low while the established structure is bearish.
- **CHOCH:** the first closed-candle close beyond the relevant protected swing
  against an established direction. Without a known direction/protected swing,
  the result is undetermined.
- A wick crossing a level without a close beyond it is not a confirmed break.
- A close equal to the level is not a strict break.

## Validation rules

1. Consume only validated, closed candles and confirmed swings.
2. Keep the swing reference, close, timestamps, direction, and rule version in
   the event evidence.
3. Prevent one candle/event from being counted repeatedly on every scan.
4. If reference structure is missing, contradictory, or stale, return
   `unconfirmed`/`insufficient_data` rather than infer a break.
5. Add tests for bullish/bearish closes, wick-only crosses, equal closes, and
   missing trend context. Assert the confirmation timestamp.

## Example

If a confirmed swing high is `1.1050`, a wick to `1.1060` with close `1.1048`
does not confirm bullish BOS. A closed candle at `1.1052` can qualify only
when the existing trend and swing reference satisfy the rule above.
