---
name: frontend-architecture
description: Maintain clear frontend boundaries, data flow, and module organization while evolving the existing React application.
---

# Frontend architecture

## Purpose and scope

Guide the structure and integration boundaries of the browser application.
Own module responsibility, data flow, and architectural change; defer React
component details to `react-best-practices` and state ownership to
`frontend-state-management`.

## When to activate

- A feature spans pages, shared components, hooks, and API access.
- The user requests a frontend architecture review or structural refactor.
- Existing UI boundaries make behavior difficult to test or safely extend.

## Core principles

- Inspect the current source and dependency graph before proposing a new
  pattern.
- Keep presentation, state orchestration, API transport, and domain rules
  separated according to existing project conventions.
- The frontend presents validated backend analysis; it does not calculate
  market facts, risk values, or SMC events.
- Prefer incremental boundaries over speculative infrastructure.

## Recommended workflow

1. Trace the relevant view from its entry point through components, hooks, API
   types, and backend contract.
2. Identify existing shared helpers and tests before adding abstractions.
3. State the smallest boundary change that resolves the requirement.
4. Implement the change without altering unrelated API or business behavior.
5. Add focused tests at the boundary and verify the frontend build/type checks.

## Technical and quality requirements

- In this repository, verify current conventions in `frontend/src`; the app
  uses React, TypeScript, Vite, page-level views, a typed API client, and
  reusable components. Do not assume a router or state library is present.
- Keep API transport centralized in the existing client and describe payloads
  with explicit types.
- Keep backend-derived numbers and provenance intact through presentation.
- Avoid unnecessary state duplication, circular module dependencies, and
  frontend-only substitutes for backend rules.
- Do not change backend contracts to simplify a UI unless the request explicitly
  includes backend work.

## Common mistakes to avoid

- Introducing a state manager, router, or component framework before proving a
  concrete need.
- Reimplementing API fetch behavior in individual screens.
- Moving business decisions into components or hooks.
- Refactoring broad areas when one focused boundary is sufficient.

## Expected deliverables

- A short data-flow and responsibility summary for the affected feature.
- Focused source changes consistent with current project structure.
- Boundary-focused tests and validation results.

## Validation checklist

- [ ] Relevant view-to-API flow and types were inspected.
- [ ] Existing shared patterns were reused where suitable.
- [ ] Domain calculations remain in the backend.
- [ ] No accidental API or business behavior changed.
- [ ] Affected tests and type/build checks pass.
- [ ] New abstractions have a demonstrated use case.

## Related skills

Use `react-best-practices` for component code, `frontend-state-management` for
state ownership, `frontend-testing` for test strategy, and
`chart-data-visualization` for chart data presentation.
