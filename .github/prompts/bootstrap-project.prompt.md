# Bootstrap project prompt

Inspect the existing SMC Forex Agent workspace before changing anything.
Preserve useful files and explain conflicts with the requested layout rather
than overwriting them blindly.

Build Phase 1 only:

- Python 3.11+, FastAPI, Pydantic Settings, logging, API error handling, health
  route, typed configuration, and focused pytest coverage.
- Keep the backend native to Windows. Docker Compose may start PostgreSQL and
  optional Redis, but not the backend or MT5.
- Add project instructions, a coding agent, prompts, and beginner-oriented
  Agent Skills.
- Add configurable watchlist/timeframe/scanner and conservative risk-limit
  examples. They are guardrails, not strategy recommendations.

Do not implement MT5 connectivity, market scanning, SMC algorithms, AI
providers, broker execution, or frontend behavior. Do not generate fake live
market data. Run tests and report exactly what is ready and what remains.
