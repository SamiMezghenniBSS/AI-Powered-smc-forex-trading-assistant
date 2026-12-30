# SMC Forex Agent

A read-only Forex analysis assistant foundation for beginner-level Smart Money
Concepts. Phase 1 provides the native Windows FastAPI backend, validated
configuration, health and error handling, PostgreSQL/optional Redis
infrastructure, tests, documentation, and Copilot customizations.

No market-data integration, SMC calculation, AI provider, scanner behavior,
frontend, or broker execution is included in Phase 1.

## Architecture

The Python backend lives in `backend/app`, organized by API, core settings,
database, market-data contracts, analysis, scanner, agent, risk, and trading
responsibilities. PostgreSQL is accessed through the database layer. The
React/TypeScript frontend and broker-facing capabilities are future work.

Docker Compose runs PostgreSQL and optional Redis only; it never runs the
backend or requires the MetaTrader 5 desktop terminal.

## Prerequisites

- Windows 11, Git, and Python 3.11 x64.
- Docker Desktop with Docker Compose v2 when using PostgreSQL.

Create the environment from the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Start PostgreSQL if needed:

```powershell
docker compose up -d postgres
```

Start the backend and run tests:

```powershell
python -m uvicorn app.main:app --app-dir backend --reload
python -m pytest
```

Health check: <http://localhost:8000/api/v1/health>

## Roadmap

1. Phase 1 — backend foundation and project customizations.
2. Phase 2 — read-only native Windows MT5 historical market data.
3. Later — deterministic closed-candle SMC, risk validation, UI, and AI
   interpretation. The AI must explain validated Python results and never
   invent or calculate market facts.
