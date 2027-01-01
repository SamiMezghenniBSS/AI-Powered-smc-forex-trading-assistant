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
- Manual multi-timeframe analysis and watchlist scans use one shared analysis
  service.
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

## Phase 7 hybrid scanner and manual review

The automatic scanner analyzes every enabled database watchlist entry on the
configured H4/H1/M15/M5 pipeline at a default 15-minute interval. The default
seven-pair watchlist is in `config/watchlist.yaml`. `symbol_mappings` can map a
canonical pair such as `EURUSD` to a broker suffix such as `EURUSD.pro`; the
watchlist API also manages enabled state and mappings.

A scan candidate is created only when H4 and H1 are aligned and the latest
confirmed, closed M15 BOS has the same direction. M5 remains separate
confirmation evidence and conflicts are never hidden. Candidate identity is
based on the symbol, direction, and confirmed BOS, so repeated scans update
the existing setup instead of creating duplicate alerts or history entries.
Failures for an individual symbol are logged and returned with that scan;
remaining symbols continue.

The manual endpoints `POST /api/v1/analysis/pair` and
`POST /api/v1/scanner/analyze` accept a symbol, optional `timeframe_config`,
optional `analysis_parameters`, and optional `as_of`. They use the same
multi-timeframe service and candidate rule as automatic scanning.
`/api/v1/analysis/historical-pair` remains available for explicit date-range
OHLC evidence requests.

Setup states are persisted with analysis evidence and transitions:
`DETECTED`, `WAITING_CONFIRMATION`, `CONFIRMED`, `INVALIDATED`, `EXPIRED`, and
`REJECTED`. Pending setups expire after the configurable
`scanner.setup_expiration_hours` (24 hours by default). A later opposite M15
BOS invalidates an active candidate. Every `CONFIRMED` state requires an
explicit call to `POST /api/v1/scanner/setups/{id}/confirm` with
`confirm: true` and a user-proposed entry, stop-loss, take-profit, and risk
percentage. The deterministic risk engine must return `VALID` first.

The scanner never invents trade prices or risk percentages. Account balance
and currency plus tick, contract, and volume specifications are obtained
server-side through read-only MT5 account/symbol data and are not returned as
raw account details. Daily theoretical risk and active theoretical-position
count are computed from persisted, user-confirmed setups; they are not broker
positions or evidence of execution. Missing MT5/specification data, currency
conversion requirements, or other required risk inputs keep the setup waiting.
A confirmed setup is only a human-approved theoretical review result; it does
not place an order.

Risk input provenance is explicit:

- Entry, stop-loss, take-profit, and risk percentage come only from the user's
  confirmation request.
- Current balance and account currency come from read-only MT5 `account_info`.
- Contract size, tick size/value, volume step, and minimum/maximum volume come
  from read-only MT5 `symbol_info` for the mapped broker symbol. The MT5 tick
  value is interpreted in the account/deposit currency; values are not
  converted or inferred by the application.
- Daily confirmed risk and current theoretical positions come from persisted
  setup confirmation/status history.
- The limits and reward/risk threshold come from `config/trading.yaml`.

Confirmations are serialized within the running application process to prevent
duplicate concurrent confirmation of the same setup. The current Phase 7
deployment model is a single backend process; multi-worker/distributed risk
reservation is future operational hardening.

Scanner controls and retrieval endpoints:

- `POST /api/v1/scanner/start` and `/stop`; `GET /api/v1/scanner/status`.
- `GET` and `PUT /api/v1/scanner/watchlist`.
- `POST /api/v1/scanner/scan` to trigger a scan; `GET
  /api/v1/scanner/results/latest` to retrieve the latest persisted result.
- `GET /api/v1/scanner/setups/history` for setup and transition history.

PostgreSQL is required for scanner persistence. The SQLAlchemy scanner tables
are initialized lazily on the first persistence request, so application
startup and health checks still do not require a database or MT5 terminal.
Unit tests use SQLite and deterministic market/risk fixtures.

## Phase 9 historical backtesting

`POST /api/v1/backtesting/run` replays historical candles chronologically and
returns a structured report. `GET /api/v1/backtesting/reports/{report_id}`
retrieves a report while it remains in the current backend process (the most
recent 100 reports are retained; reports are not persisted across restarts).
Both endpoints are available in the FastAPI `/docs` interface.

The default multi-timeframe roles are H4/H1/M15/M5, with M5 used as the
execution timeframe. Each timeframe must have validated historical candles for
the requested range. Setups are detected from closed M5 BOS/CHOCH evidence,
must agree with the existing multi-timeframe directional analysis, and are
validated by the existing risk engine. A valid setup enters no earlier than the
next M5 candle's open. No setup automatically becomes a trade: risk failures,
timeframe conflicts, missing confirmed stops, invalid next-bar entries, and
setups without a later entry candle are recorded as rejected or expired.
For each BOS/CHOCH, the stop is the latest opposing swing already confirmed
before the break candle; the target is derived from the configured risk/reward
multiple. A new report is for one symbol, grouped by that symbol, its execution
timeframe, and BOS/CHOCH setup type.
The backtester reads through the configured `MarketDataProvider` and validates
symbol/timeframe identity, continuity, and candle closes; it does not apply the
live-analysis staleness cutoff to a historical range.

To run a backtest, start the API with a configured historical market-data
provider (for example, native Windows MT5 with `MARKET_DATA_PROVIDER=mt5`), then
submit a request. Supply account and broker symbol specifications captured no
later than the backtest start; the engine does not infer historic pip/tick
values or currency conversion. The following PowerShell illustrates the
request shape; replace the sample account and instrument values with verified
historical inputs for the selected symbol and period:

```powershell
$body = @{
  symbol = "EURUSD"
  start = "2024-01-01T00:00:00Z"
  end = "2024-02-01T00:00:00Z"
  risk_percent = 0.5
  target_risk_reward_ratio = 2.0
  spread_price = 0.0001
  slippage_price = 0.00002
  commission_per_lot_per_side = 0
  account = @{
    balance = 10000
    currency = "USD"
    captured_at = "2023-12-31T23:59:00Z"
    source = "operator-provided historical snapshot"
  }
  symbol_specifications = @{
    contract_size = 100000
    tick_size = 0.0001
    tick_value_per_lot = 1
    tick_value_currency = "USD"
    volume_step = 0.01
    minimum_volume = 0.01
    maximum_volume = 100
    captured_at = "2023-12-31T23:59:00Z"
    source = "operator-provided historical broker specifications"
  }
} | ConvertTo-Json -Depth 8
$report = Invoke-RestMethod `
  -Uri "http://localhost:8000/api/v1/backtesting/run" `
  -Method Post -ContentType "application/json" -Body $body
$report.metrics
Invoke-RestMethod `
  -Uri "http://localhost:8000/api/v1/backtesting/reports/$($report.report_id)"
```

Spread, slippage, commission, risk percentage, and target risk/reward ratio are
explicit request inputs (zero cost values must be stated when applicable).
The shared risk engine's theoretical size is capped down for configured
slippage and round-turn commission before a simulated entry.

Spread and slippage are price units. Historical OHLC is treated as bid data;
the model applies spread and adverse slippage to simulated fills and charges
commission per lot per side. If one OHLC candle touches both stop and target,
the stop is assumed first. Trades still open at the end of the data are
liquidated at the last available close with adverse costs. Reports include
setup decisions, trade-by-trade results, metrics and grouped metrics, equity
curve, actual candle ranges, execution assumptions, and simulation limitations.
OHLC bars cannot establish exact intrabar price ordering, and account/spec
values and transaction costs are assumed constant over the historical period.
Backtesting is hypothetical only; it performs no broker execution.

## Architecture

```text
backend/
  app/
    api/          FastAPI routers and exception responses
    core/         Pydantic settings, logging, YAML configuration
    market_data/  Provider contract, MT5 adapter, validation, and history
    analysis/     Deterministic beginner SMC and multi-timeframe evidence
    scanner/      Hybrid multi-timeframe scan, lifecycle, and scheduler
    agent/        LLM provider abstraction and grounded evidence explanation
    risk/         Deterministic setup validation and theoretical sizing
    trading/      Reserved; broker order execution is prohibited
    database/     SQLAlchemy models, scanner repository, and session setup
frontend/         Separate React/Vite application; no trading calculations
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
- React, TypeScript, Vite, and TradingView Lightweight Charts power the
  separate Phase 8 frontend in `frontend/`.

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
- Historical OHLC evidence: `POST /api/v1/analysis/historical-pair`
- Multi-timeframe overview: `POST /api/v1/analysis/multi-timeframe`
- Risk setup validation: `POST /api/v1/risk/validate`
- AI evidence explanation: `POST /api/v1/agent/analyze`
- One-off watchlist scan: `POST /api/v1/scanner/scan`

The configured scanner also runs on the configured interval when MT5 is
selected and enabled; it waits one interval before the first scheduled scan.
Manual and automatic multi-timeframe analysis use the same service. No broker
execution or automatic confirmation is present.

Example manual request:

```json
{
  "symbol": "EURUSD",
  "timeframe_config": {
    "higher_timeframe": "H4",
    "intermediate_timeframe": "H1",
    "areas_timeframe": "M15",
    "confirmation_timeframe": "M5",
    "include_confirmation": true,
    "history_candles": 200,
    "minimum_candles": 20
  },
  "analysis_parameters": {
    "history_candles": 200,
    "minimum_candles": 20
  }
}
```

An explicit human approval request includes proposed prices and risk:

```json
{
  "proposal": {
    "entry": 1.1,
    "stop_loss": 1.099,
    "take_profit": 1.102,
    "risk_percent": 0.5
  },
  "acknowledge_timeframe_conflicts": false,
  "confirm": true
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

The tests use local deterministic provider fixtures and SQLite; they do not
need PostgreSQL, an MT5 terminal, a broker account, or network access.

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
7. **Phase 7 — Hybrid scanner:** implemented multi-timeframe watchlist scans,
   manual analysis, persistent setup history, risk-gated human confirmation,
   and scanner controls; no order execution.
8. **Phase 8 — Dashboard:** React/TypeScript dashboard implemented against
   the read-only API. It provides overview, scanner, pair analysis/chart,
   setup review, watchlist management, and AI explanations.
9. **Future:** authentication, database migrations, retention policies, and
   operational hardening for the read-only analysis pipeline.

## Phase 8 Forex SMC dashboard

The React/Vite application is isolated under `frontend/` and communicates
through typed clients with the FastAPI `/api/v1` endpoints. During development,
Vite proxies `/api` to `http://127.0.0.1:8000`; run the backend and frontend in
separate PowerShell terminals:

```powershell
# Terminal 1: repository root
.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload

# Terminal 2
Set-Location frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. The dashboard includes service/scanner status,
latest scan and setup activity, a filterable market table, manual
multi-timeframe analysis, validated historical candlesticks and returned SMC
overlays, setup lifecycle/risk review, and optional AI explanations. Setup
confirmation sends the user's proposal to the existing deterministic risk
engine; it never submits a broker order. Disconnected MT5 and missing analysis
data are shown as unavailable rather than replaced with sample prices.

The watchlist can be edited through the existing scanner API. Analysis
timeframe preferences are stored in the browser and apply to manual analysis.
The current backend has no settings-write API for changing server scan
intervals, risk limits, or LLM provider/model configuration; those remain
backend `config/` and environment settings. The dashboard does not expose
provider credentials or passwords. It does not provide a direct edit field for
those server-owned settings.

Run frontend checks and create a production bundle:

```powershell
Set-Location frontend
npm test
npm run build
```