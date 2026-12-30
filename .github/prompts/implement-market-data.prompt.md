# Implement market data prompt

Implement the explicitly requested market-data phase after reviewing the
existing project and its `MarketDataProvider` contract.

- Run MT5-dependent code natively on Windows beside the installed MT5 desktop
  terminal; keep Docker limited to PostgreSQL/optional Redis.
- Fetch broker-sourced historical OHLC data only. Expose no order or position
  execution operations.
- Normalize and validate timestamps, symbols, timeframe, OHLC relationships,
  gaps, and staleness. Return explicit unavailable/error states; never fill
  missing candles with invented prices.
- Only closed candles may enter confirmed structure or pattern analysis.
- Use deterministic fixtures in tests and prove startup does not require MT5.
- Keep provider-specific types behind `MarketDataProvider`, then route manual
  pair analysis and automatic scanning through the same downstream pipeline.

Add focused unit/integration tests for successful data, unavailable terminal,
invalid response, and closed-candle filtering. Do not implement SMC pattern
recognition, AI-provider calls, or trading operations in this task.
