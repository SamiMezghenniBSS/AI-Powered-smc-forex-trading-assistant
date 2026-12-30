---
name: trade-validation
description: Validate a proposed setup against supplied closed-candle evidence and configured deterministic risk limits, returning explicit pass, fail, or insufficient-data outcomes.
---

# Setup validation

## Scope and responsibilities

Use for review of proposed analysis/setup data only. Validation is not order
placement and does not guarantee a trade outcome. Python produces all numeric
and rule results; the AI can summarize them.

## Technical definitions

- `valid`: all required data is present and validated, deterministic
  structural/pattern requirements pass, and every configured guardrail passes.
- `invalid`: a known required condition fails (for example an exceeded cap or
  missing required stop loss).
- `insufficient_data`: necessary provider evidence, calculation, timestamp, or
  provenance is missing or uncertain.
- An open candle, fabricated input, stale data, or unknown source cannot
  support a valid result.

## Validation rules

1. Verify source, symbol, timeframe, closed-candle timestamps, and data quality.
2. Verify the supplied Python analysis references valid evidence and no future
   candles.
3. Compare only supplied deterministic calculations with configured limits.
4. Return status, passed/failed checks, evidence references, and reasons.
5. Do not convert insufficient data into a pass, issue a trading instruction,
   or invoke broker operations.

## Example

If a required stop-loss value is absent, return `invalid` when policy explicitly
requires it; if the policy or risk calculation itself is unavailable, return
`insufficient_data`. Explain the distinction instead of inventing a stop.
