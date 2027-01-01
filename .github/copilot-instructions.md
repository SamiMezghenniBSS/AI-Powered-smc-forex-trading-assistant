# SMC Forex Agent — repository instructions

## Architecture

- Keep the backend in `backend/app`, organized by responsibility. API routes
  orchestrate application services; domain calculations must not live in routes.
- Keep provider-specific code behind a `MarketDataProvider` interface. Manual
  pair analysis and automatic scanning must use the same analysis pipeline.
- Keep PostgreSQL access behind the database layer. Redis is optional.
- The backend runs natively on Windows with the MT5 desktop terminal. Compose
  may run PostgreSQL and optional Redis only; never require MT5 in a container.
- Keep the React/TypeScript frontend out of Phase 1.

## Python standards

- Support Python 3.11; use type hints, small cohesive modules, and Pydantic
  models for validated external/configuration data.
- Follow existing naming, formatting, error, logging, and dependency patterns.
- Validate inputs at boundaries. Raise explicit, actionable errors; do not
  silently substitute values or hide failures with broad exception handling.
- Add dependencies only when required, declare them in project manifests, and
  keep optional integrations optional.

## Testing and workflow

- Add focused pytest cases for new behavior and for relevant boundary/invalid
  inputs. Run the narrow tests first, then the full suite when practical.
- Preserve existing files and behavior. Inspect a file before changing it;
  avoid unrelated cleanups and generated artifacts.
- Work incrementally: inspect, state the smallest coherent change, implement,
  run tests, inspect the diff, and report what remains unimplemented.
- Tests must not require a broker account, a live terminal, network access, or
  real secrets. Use explicit fixtures only where tests need sample candles.

## SMC methodology boundaries

- Implement beginner SMC only: swing structure, BOS/CHOCH, basic order blocks,
  and three-candle fair value gaps. Mark advanced concepts as future work.
- Python owns all deterministic candle, structure, SMC, and risk calculations.
  Do not ask an LLM to calculate indicators or determine numeric levels.
- Only closed candles can confirm a swing, break, pattern, or analysis result.
  Never use future candles, revised hindsight labels, or look-ahead data.
- Derive every market fact from provider data. Never fabricate, extrapolate, or
  silently fill missing prices, candles, timestamps, or volume.
- Keep calculations deterministic and return structured evidence, timestamps,
  source, and explicit unavailable/invalid states.

## AI hallucination prevention

- Give an AI provider only validated structured results and their provenance.
- The model may explain supplied results in plain language; it must not create
  market prices, indicators, SMC events, confidence scores, or risk values.
- When evidence is missing, contradictory, stale, or invalid, say so and do
  not present a trade thesis as confirmed.
- Separate observed facts, deterministic conclusions, and uncertainty.

## Security and broker restrictions

- This product is read-only. Never implement order submission, modification,
  deletion, position management, or any other broker execution operation.
- MT5 access is native Windows and read-only market data only. Do not add
  execution APIs or require credentials for startup.
- Keep secrets in environment variables or a secret manager. Never commit
  tokens, passwords, account identifiers, `.env`, or private market data.
- Do not log credentials, full environment settings, or sensitive broker data.
- Treat external market/provider payloads as untrusted input and validate them.

## Phase discipline

- Phase 1 is foundation only: FastAPI startup, settings, config, health/errors,
  PostgreSQL/optional Redis infrastructure, tests, docs, and customizations.
- Do not add MT5 integration, SMC algorithms, AI providers, scanner behavior,
  broker execution, or frontend features unless a later phase explicitly asks.
- Configuration examples are operator-adjustable guardrails, not profitable
  strategy parameters or financial advice.

## Copilot agents and skill routing

- Use `smc-trading-agent` for backend and deterministic SMC project work; keep
  its beginner methodology, phase limits, and broker restrictions in force.
- Use `ui-ux-designer` for product discovery, user flows, visual redesign, or
  frontend UX work. It must inspect the current application, interview the user,
  present multiple visual directions, and receive explicit approval before
  implementing a selected direction.
- Use `technical-documentation-agent` only after the frontend redesign is
  completed and explicitly approved. This agent owns the final project
  documentation phase and must document verified implementation only.
- Activate the focused skills under `.github/skills/` when their specific
  responsibilities apply:
  - `ui-ux-designer` for user discovery, task flows, and interaction design;
    `visual-design` for exploring an appearance after preferences are known;
    `design-system` for reusable tokens and component visual rules;
    `responsive-web-design` for viewport adaptation; and
    `web-accessibility` for semantics, keyboard, contrast, and assistive
    technology.
  - `frontend-architecture` for module boundaries and data flow;
    `react-best-practices` for React components and hooks;
    `frontend-state-management` for state ownership and lifetime;
    `frontend-testing` for behavior-focused frontend tests; and
    `chart-data-visualization` for faithful, accessible chart presentation.
  - In the final documentation phase only, use `technical-writing` for
    audience-focused prose; `software-architecture-documentation` for verified
    system structure; `diagramming` for source-backed diagrams;
    `api-documentation` for registered HTTP contracts; and
    `database-documentation` for declared persistence models and verified
    database behavior.
  - Existing SMC skills remain authoritative for their focused domain:
    `smc-beginner`, `market-structure`, `bos-choch`, `fair-value-gaps`,
    `order-blocks`, `multi-timeframe-analysis`, `risk-management`,
    `trade-validation`, and `mt5-market-data`.
- Use only the skills relevant to the task. Related skills can be combined
  where responsibilities meet, but do not duplicate their specialized
  guidance or broaden the requested scope.

## Visual design approval gate

- Understand and inspect the existing application before proposing a redesign.
- Ask the user about goals, audience, constraints, and visual preferences
  before proposing a new visual identity. Never assume preferred colors,
  typography, layout, density, or style.
- Present multiple distinct options with their tradeoffs. Do not implement
  frontend visual changes until the user explicitly approves a direction.
- After approval, preserve business logic and API contracts unless the user
  explicitly requests a separately scoped change.

## Final documentation phase

- The final planned project phase is technical documentation, and it begins
  only after the frontend redesign has been completed and approved.
- Base architecture, API, database, and frontend documentation on inspected
  source code, schemas, tests, and configuration. Identify unknown or ambiguous
  details; do not invent implementation.
- Distinguish implemented functionality from planned, optional, or unsupported
  functionality. The documentation phase does not authorize application
  feature changes.
