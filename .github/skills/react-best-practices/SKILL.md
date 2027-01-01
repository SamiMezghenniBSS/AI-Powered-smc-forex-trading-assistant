---
name: react-best-practices
description: Implement and review maintainable, typed React components and hooks using the repository's established patterns.
---

# React best practices

## Purpose and scope

Apply sound React component and hook practices to frontend features. This skill
owns component composition and lifecycle behavior, not application-wide
architecture or state-management selection.

## When to activate

- Creating or changing React components, hooks, or component interactions.
- Reviewing rendering, effects, accessibility, or component API design.
- Fixing a React-specific bug such as stale state or unnecessary effects.

## Core principles

- Keep components focused on a clear responsibility and give them explicit,
  typed interfaces.
- Prefer composition and derived values over duplicated state.
- Use effects only to synchronize with external systems, not to sequence
  ordinary render calculations.
- Follow the installed React and TypeScript versions and existing conventions.

## Recommended workflow

1. Read the component, its callers, shared primitives, and nearby tests.
2. Identify which data is input, derived, locally interactive, or external.
3. Make the smallest component or hook change that preserves existing behavior.
4. Handle async loading, error, empty, and success states explicitly.
5. Test observable interaction and accessibility behavior; use
   `frontend-testing` for test design.

## Technical and quality requirements

- Keep props and API data explicitly typed; avoid `any` and unsafe casts.
- Use stable keys for collections and stable callbacks only when a measured or
  semantic need exists.
- Clean up subscriptions, timers, and listeners established by effects.
- Prevent outdated async responses from replacing newer view state where
  requests may overlap.
- Use semantic HTML and accessible names; see `web-accessibility`.

## Common mistakes to avoid

- Using effects to copy props into state or calculate values already available
  during render.
- Suppressing dependency warnings without resolving stale closures.
- Premature memoization or deeply generic component APIs.
- Swallowing request failures or returning success-shaped fallback content.

## Expected deliverables

- Small, typed component or hook changes with clear state transitions.
- Focused tests for introduced interaction or edge-case behavior.
- A concise note about any intentionally preserved behavior.

## Validation checklist

- [ ] Call sites and existing component conventions were checked.
- [ ] State is not duplicated unnecessarily.
- [ ] Effects synchronize with external systems and clean up correctly.
- [ ] Async failures and empty states are explicit.
- [ ] Types and accessible semantics remain intact.
- [ ] Focused frontend tests pass.

## Related skills

Use `frontend-architecture` for module boundaries,
`frontend-state-management` for ownership and persistence, and
`frontend-testing` for verification.
