---
name: mt5-market-data
description: Implement the future native Windows MetaTrader 5 read-only market-data adapter behind the provider interface, without requiring MT5 during app startup.
---

# Native MT5 market data

## Scope and responsibilities

Use only when a later phase explicitly requests MT5 market data. Keep this
adapter in the provider layer and use a `MarketDataProvider` contract so
analysis is not coupled to MetaTrader5. This skill does not add broker
execution.

## Technical boundaries

- Python and the installed MT5 desktop terminal run natively on Windows.
- The MT5 Python dependency is optional and must not be imported during
  application startup.
- Restrict calls to read-only historical rates/quotes. Do not add order send,
  modify, close, cancel, or account-position mutation APIs.
- Normalize provider timestamps to aware UTC and preserve symbol/timeframe
  identity and the source of each candle.
- Exclude the forming candle; determine closure from timeframe and timestamp
  using a tested, explicit policy. If terminal/server time or closure is
  uncertain, do not call it closed.
- Do not require credentials or an active terminal for health checks or unit
  tests.

## Validation rules

Validate returned arrays for absence/empty values, OHLC consistency, duplicate
timestamps, timeframe spacing, ordering, and supported symbols. Surface
unavailable/invalid data explicitly. Never turn an MT5 error into fabricated
prices or an empty success response.

## Example

If the terminal is unavailable, return a typed provider-unavailable result
with the error context. Keep `/health` successful and do not attempt to start
the terminal as a side effect.
