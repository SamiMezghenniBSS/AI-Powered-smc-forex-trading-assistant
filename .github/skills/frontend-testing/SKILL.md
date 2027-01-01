---
name: frontend-testing
description: Test frontend behavior through user-visible interactions, meaningful boundary cases, and deterministic API fixtures.
---

# Frontend testing

## Purpose and scope

Design focused tests that demonstrate frontend behavior and protect integration
boundaries. Test what a user can observe rather than React internals or
implementation details.

## When to activate

- A frontend behavior or bug fix is implemented.
- A component, API client, hook, chart, or page needs focused verification.
- Existing tests are brittle or fail to cover a reported interaction.

## Core principles

- Use the repository's configured runner and testing utilities.
- Prefer behavior-level assertions and deterministic fixtures.
- Mock external boundaries, not the implementation under test.
- Keep tests independent of live network, broker, database, or secret values.

## Recommended workflow

1. Inspect package scripts and nearby tests to find the established runner and
   fixture style.
2. Identify one or more observable outcomes that would fail without the change.
3. Use Testing Library queries by role, label, and visible text where practical.
4. Mock API responses and failure cases at the transport boundary.
5. Run the narrow test file or selector first, then the relevant suite and
   build/type check.

## Technical and quality requirements

- This repository uses Vitest and Testing Library; verify the current
  configuration and versions before using specialized APIs.
- Cover relevant success, loading, empty, error, and interaction states without
  duplicating every possible permutation.
- Keep time, randomness, and network outcomes deterministic.
- For charts, test accessible summaries and data-to-view behavior in addition
  to any chart-library-specific rendering contract.
- Do not weaken assertions or add sleeps to conceal asynchronous defects.

## Common mistakes to avoid

- Testing private state, hook implementation details, or CSS class names when a
  user-visible assertion is possible.
- Requiring a live API, MT5 terminal, or real broker data.
- Asserting a constant or trivial accessor instead of a meaningful behavior.
- Over-mocking the component so the behavior under test never runs.

## Expected deliverables

- A small set of deterministic regression tests for changed behavior.
- Reproducible command(s) and clear results for focused validation.
- A note explaining any boundary that remains untested.

## Validation checklist

- [ ] Existing test conventions and scripts were checked.
- [ ] Tests fail for the relevant regression and pass with the fix.
- [ ] Fixtures are explicit and deterministic.
- [ ] Assertions focus on user-visible behavior.
- [ ] No external service, real secret, or broker is required.
- [ ] The focused tests and relevant type/build checks pass.

## Related skills

Use `react-best-practices` for component behavior,
`frontend-architecture` for integration boundaries, and
`chart-data-visualization` for chart-specific validation.
