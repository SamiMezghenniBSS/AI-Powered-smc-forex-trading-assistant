---
name: smc-beginner
description: Apply the project's beginner-only Smart Money Concepts vocabulary and evidence rules when designing, implementing, or explaining SMC analysis.
---

# Beginner SMC boundaries

## Scope and responsibilities

Use this skill for beginner-level market-structure and pattern work in this
project. Define deterministic Python rules and tests; do not turn this skill
into an analysis engine or ask an LLM to calculate market facts.

Include only:

- Confirmed swing highs/lows and basic trend structure.
- Break of Structure (BOS) and Change of Character (CHOCH).
- Basic order-block candidates.
- Three-candle Fair Value Gaps (FVGs).

Liquidity sweeps, inducement, mitigation theory, premium/discount frameworks,
AMD, breaker blocks, and other advanced concepts are future extensions. Do not
silently add them to Phase 1.

## Definitions and method

- A candle is usable evidence only after its close. The current forming candle
  cannot confirm a pivot, break, or pattern.
- A swing is a local high/low confirmed by the configured closed-candle window
  on both sides. The right-side confirmation candles must already be closed.
- BOS is a candle close beyond a previously confirmed swing in the established
  structure direction. A wick through the level alone is not a confirmed BOS.
- CHOCH is a close beyond the relevant opposing/protected swing against an
  established direction. If no direction or protected swing is available,
  report no confirmed CHOCH.
- A basic order block is a *candidate* last opposite-direction candle before a
  confirmed structural break. It is not proof of institutional activity.
- A three-candle FVG is a non-overlap between candle one's range and candle
  three's range in the direction of the gap; all three candles must be closed.

## Validation rules

1. Use only provider-sourced, validated candles with symbol, timeframe,
   timestamp, and source recorded.
2. Reject duplicate, missing, malformed, stale, or open-candle evidence rather
   than filling it or guessing.
3. Keep rule parameters explicit and deterministic; do not tune them using
   future data.
4. Return structured evidence and an explicit absent/unconfirmed/invalid state.
5. Ask for clarification if a requested concept needs a definition not present
   in these beginner rules.

## Example

Input: a candle's wick exceeds a confirmed swing high, but its close remains
below it.

Output: `BOS not confirmed`; retain the wick as observed candle data only. Do
not describe it as a confirmed break.
