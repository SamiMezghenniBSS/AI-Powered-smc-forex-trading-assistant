# Analyze Forex pair prompt

Analyze the requested pair using only supplied provider data and deterministic
Python analysis results. Do not fetch or invent prices and do not calculate
indicators or numeric SMC levels in the LLM.

Report, in order:

1. Pair, provider, requested timeframes, and latest closed-candle timestamps.
2. Higher-timeframe structure evidence and lower-timeframe evidence, as
   provided by the analysis engine.
3. Confirmed beginner-level BOS/CHOCH, basic order-block, or fair-value-gap
   results with source candle references; label absent/unconfirmed patterns.
4. Conflicts, missing candles, stale data, and uncertainty.
5. A neutral summary, not an instruction to trade.

If data is missing, unclosed, invalid, or contradictory, state that analysis is
incomplete. Never use a forming candle to confirm structure and never claim a
broker order was or should be executed.
