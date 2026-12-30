# SMC Forex Agent

A read-only Forex analysis assistant built around beginner-level Smart Money
Concepts (SMC). The application is for market analysis and decision support; it
must never submit, modify, or close broker orders.

## Phase 1 foundation

The foundation includes:

- Native Windows FastAPI backend, environment settings, logging, and health API.
- Validated YAML watchlist, scanner defaults, and configurable risk guardrails.
- PostgreSQL via Docker Compose; Redis is an optional Compose profile.
- Copilot repository instructions, a coding agent profile, task prompts, and
  nine focused Agent Skills.
- Tests for startup, health, settings, YAML configuration, and API errors.

## Phase 2 market data

- Native Windows-only MetaTrader 5 provider, imported lazily and configured
  with `MARKET_DATA_PROVIDER=mt5`. It reads historical OHLC rates only.
- Validated UTC timestamps, OHLC values, symbol/timeframe identity, duplicate
  and missing-bar checks, and explicit stale/unavailable/invalid statuses.
- Forming candles are filtered both by the MT5 provider and the shared
  historical-data service. Normal Forex weekend closures are not treated as
  missing intraday bars.
- Manual pair analysis and watchlist scans use one shared analysis pipeline.
- Deterministic market data exists only in test fixtures; the application has
  no synthetic-price provider.

Live terminal behavior is not verified on this development machine because
MetaTrader 5 is not installed. Startup, provider behavior, errors, and pipeline
integration are tested with deterministic stubs.

## Phase 3 deterministic SMC

The Python analysis engine returns auditable beginner-level evidence for
confirmed swings, BOS/CHOCH, basic BOS-linked order-block candidates, and
three-candle Fair Value Gaps. The defaults are in `config/smc.yaml`; detector
configuration can also be supplied directly to `SMCAnalysisEngine`.

- Swing pivots use strict highs/lows with a configurable closed-candle window
  on both sides. Each pivot records its later confirmation timestamp.
- BOS/CHOCH use closed-candle close crossings of confirmed structure levels.
  Initial direction requires aligned higher highs/higher lows or lower
  highs/lower lows. A CHOCH breaks the latest opposing protected swing; each
  reference level is consumed once.
- Order-block outputs are candidates only: the last opposite-direction candle
  in a configurable pre-BOS search window. The full range or body is explicit
  configuration. Later range overlap marks mitigation; a close beyond the
  adverse zone boundary marks invalidation.
- FVGs require strict first/third candle range non-overlap. Later candle
  interactions are tracked as partial fill, full fill, or close-through
  invalidation. The middle candle is retained as evidence.
- Invalid, gapped, duplicate, mismatched, or not-yet-closed candle inputs are
  rejected. Missing evidence is reported with explicit detector statuses,
  never filled or inferred.

These are deterministic pattern descriptions, not trade recommendations or
claims about institutional intent. Advanced SMC concepts remain out of scope.

## Phase 4 multi-timeframe analysis

`POST /api/v1/analysis/multi-timeframe` retrieves historical candles and runs
the existing SMC engine independently for H4, H1, and M15, plus optional M5
confirmation. The defaults and history thresholds are configurable in
`config/multi_timeframe.yaml`. Each timeframe retains its own source, data
status, latest closed candle and timestamp, structure direction, events, and
zones.

The overview uses H4 as the directional context and compares H4 with H1 for
the primary bullish/bearish alignment. Contradictory H4/H1 structure is
reported as mixed. M15 and optional M5 remain independent: a lower-timeframe
opposition is reported as a conflict and does not silently reverse the H4/H1
classification. Missing required data or directional evidence produces
`INSUFFICIENT_DATA`. Active OB/FVG zones and confirmed swing levels are
reported as potential support/resistance, with timestamps and evidence.
This endpoint does not create entry signals.

## Phase 5 deterministic risk validation

`POST /api/v1/risk/validate` reviews a proposed setup without executing it.
Guardrails are configured in `config/trading.yaml`; defaults are 0.5% maximum
risk per setup, 1.5% maximum projected daily risk, a 2.0 minimum reward/risk
ratio, and at most 3 concurrent theoretical positions. These are configurable
simulation examples, not safe or profitable settings.

The request must supply current daily risk usage, theoretical position count,
account balance/currency, and broker symbol specifications to receive a
complete `VALID` result. Position sizing uses the supplied contract size, tick
size/value, volume step, and account currency; no pip value or currency
conversion is assumed. Missing sizing inputs produce `INSUFFICIENT_DATA` and
no position size. All results are theoretical, include passed/failed checks
and rejection reasons, and never call broker execution APIs.

## Phase 6 AI analysis

`POST /api/v1/agent/analyze` combines the existing market-data and
multi-timeframe pipeline, deterministic SMC evidence, and an optional
risk-engine assessment. The AI provider can explain those validated results
in beginner-friendly language; it cannot calculate patterns, prices, risk, or
confidence probabilities. A `VALID` risk result is not a trade recommendation,
and this phase does not create entry triggers.

The provider interface is in `backend/app/agent/providers/`. OpenAI is the
optional first adapter; other providers can implement the same interface.
AI is disabled by default. To enable OpenAI on native Windows, install the
extra and configure `.env`:

```powershell
python -m pip install -e ".[ai-openai]"
```

```dotenv
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
LLM_TIMEOUT_SECONDS=30
OPENAI_API_KEY=your-local-key
```

The API key is read as a secret setting and is not returned or logged. When
the configured provider is called, it receives the symbol, latest closed
candles with provenance/status, structured SMC and multi-timeframe
evidence, and a reduced risk summary. Account balance, monetary risk budget,
and theoretical position size are not sent to the LLM. Without required
market evidence, the endpoint returns `DATA_UNAVAILABLE` without calling the
provider. Timeouts, provider errors, and malformed JSON produce explicit API
errors; LLM JSON is validated against a strict Pydantic schema.

The final response copies bias, timeframe conflicts, SMC patterns, and risk
results from their deterministic sources. Entry/stop/target fields are null
unless supplied by the user and accepted by the risk engine as `VALID`; any
shown levels are labeled `USER_PROPOSED`, not AI-generated signals. Conflicts,
missing confirmations, or failed risk checks force `WAIT`.

## Architecture

```text
backend/
  app/
    api/          FastAPI routers and exception responses
    core/         Pydantic settings, logging, YAML configuration
    market_data/  Provider contract, MT5 adapter, validation, and history
    analysis/     Deterministic beginner SMC and multi-timeframe evidence
    scanner/      Watchlist scan orchestration and delayed scheduler
    agent/        LLM provider abstraction and grounded evidence explanation
    risk/         Deterministic setup validation and theoretical sizing
    trading/      Reserved; broker order execution is prohibited
    database/     SQLAlchemy base and database session setup
  tests/
    unit/
    integration/
    fixtures/
config/           Watchlist and example risk-limit configuration
.github/
  agents/          Project-specific custom coding agent
  prompts/         Reusable task prompts
  skills/          Portable Agent Skills in SKILL.md format
```

The backend runs natively on Windows. When MT5 is enabled, it connects to the
installed desktop terminal for historical rates only. Docker Compose only
starts supporting services; it does not run the backend or MT5.

## Technology stack

- Python 3.11 (the MetaTrader5 PyPI release provides a Windows CPython 3.11
  wheel; see [the published package files](https://pypi.org/project/MetaTrader5/)).
- FastAPI, Pydantic Settings, SQLAlchemy, and Psycopg.
- Optional OpenAI SDK for grounded AI explanations; disabled by default.
- PostgreSQL; optional Redis for future caching.
- React and TypeScript are planned for a later frontend phase.

## Windows prerequisites

- Windows 11, VS Code, and Git.
- Python 3.11 x64. Install it from python.org or the Microsoft Store and verify
  that `py -3.11 --version` works.
- Docker Desktop with Docker Compose v2 for PostgreSQL and optional Redis.
- MetaTrader 5 desktop terminal for live rates. The terminal and backend must
  run natively on Windows; neither MT5 nor the backend is in Docker.

Python 3.11 compatibility was checked against MetaQuotes' published Windows
`cp311-win_amd64` wheel. The current development machine has neither Python
3.11 nor MT5 installed; tests ran in its existing Python 3.14 virtualenv.

## Python environment setup

From the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `DATABASE_URL` in `.env` to use PostgreSQL running in Docker. No MT5 Python
package is installed by `requirements.txt`. To enable native MT5 history
retrieval, install its optional Windows package and configure the provider:

```powershell
python -m pip install -e ".[mt5]"
```

Install and launch the MetaTrader 5 desktop terminal natively on Windows, then
sign in to the intended account in the terminal itself. Make the desired
broker symbols available in Market Watch and allow the terminal to download
their history. The application does not accept or store MT5 passwords.
`MARKET_DATA_PROVIDER=mt5` enables the provider; the terminal is initialized
only for an MT5 data request and is shut down after that operation, not at
application startup. A missing terminal produces explicit unavailable results
rather than fabricated data. Set the provider to `unconfigured` to disable
market-data access; analysis requests then respond with HTTP 503.

MT5 diagnostic endpoints are available under `/api/v1/market-data/mt5/`:

- `GET /health`, `/terminal`, and `/account` report connection status and
  allow-listed information. Account output is limited to currency, leverage,
  and trade mode; it does not include the login, server, or password.
- `GET /symbols` lists available symbols; `GET /symbols/{symbol}/availability`
  checks a symbol; `POST /symbols/{symbol}/select` may add it to terminal
  Market Watch. Selection affects terminal visibility only and does not place
  or modify broker orders.

To opt in to the live-terminal integration test, run it on native Windows
with the terminal and MT5 package available:

```powershell
$env:RUN_MT5_INTEGRATION = "1"
$env:MT5_TEST_SYMBOL = "EURUSD"
python -m pytest backend\tests\integration\test_mt5_integration.py
Remove-Item Env:RUN_MT5_INTEGRATION, Env:MT5_TEST_SYMBOL
```

The live test is skipped by default. Unit and API tests use mocked terminal
responses and need no broker connection.

Start the backend from the repository root:

```powershell
python -m uvicorn app.main:app --app-dir backend --reload
```

Open:

- Health check: <http://localhost:8000/api/v1/health>
- Swagger UI: <http://localhost:8000/docs>
- ReDoc: <http://localhost:8000/redoc>
- Manual pair evidence: `POST /api/v1/analysis/pair`
- Multi-timeframe overview: `POST /api/v1/analysis/multi-timeframe`
- Risk setup validation: `POST /api/v1/risk/validate`
- AI evidence explanation: `POST /api/v1/agent/analyze`
- One-off watchlist scan: `POST /api/v1/scanner/scan`

The configured scanner also runs on the configured interval when MT5 is
selected. Its result collection uses the same pipeline as manual analysis.
No broker execution or automatic entry signal is present.

Example manual request:

```json
{
  "symbol": "EURUSD",
  "start": "2026-12-29T00:00:00Z",
  "end": "2026-12-30T00:00:00Z",
  "timeframes": ["H4", "H1", "M15", "M5"],
  "limit": 200
}
```

## Docker services

Start PostgreSQL only:

```powershell
docker compose up -d postgres
```

Redis is optional and starts only when requested:

```powershell
docker compose --profile cache up -d
```

The backend is intentionally not a Compose service. Configure the local
development password in `.env`; the example credentials are not for production.

## Tests

```powershell
python -m pytest
```

The tests use local deterministic provider fixtures and do not need a live
database, MT5 terminal, broker account, or network connection.

## Development roadmap

1. **Phase 1 — Foundation:** app structure, config, safe defaults, API, tests,
   docs, and Copilot customizations.
2. **Phase 2 — Market data:** implemented behind the provider interface;
   validate against an installed Windows terminal and broker feed before
   operational use.
3. **Phase 3 — Deterministic SMC:** beginner closed-candle swings, BOS/CHOCH,
   order-block candidates, and FVGs are implemented and unit tested.
4. **Phase 4 — Multi-timeframe analysis:** independent H4/H1/M15 analysis,
   optional M5 confirmation, explicit conflicts, and structured overview.
5. **Phase 5 — Risk and validation:** implemented deterministic risk
   calculations and explicit setup-validation outcomes; no order placement.
6. **Phase 6 — AI analysis:** implemented behind a configurable provider;
   deterministic evidence and risk checks remain authoritative.
7. **Phase 7 — Interface:** develop the future React/TypeScript client against
   the read-only API.
8. **Future:** persistence and operational hardening after the read-only
   analysis pipeline is validated.