---
name: frontend-state-management
description: Choose clear ownership and lifetimes for server, page, and user-interface state in the frontend.
---

# Frontend state management

## Purpose and scope

Decide where frontend state belongs and how it changes over time. Focus on
server-sourced data, transient interaction state, and any explicitly persistent
preferences; do not select a library by default.

## When to activate

- A feature shares or synchronizes state across components or pages.
- Duplicate requests, stale state, or confusing loading transitions appear.
- A preference needs a defined persistence or reset policy.

## Core principles

- Classify state by source of truth and lifetime before choosing its owner.
- Keep server data derived from the typed API response and refresh it through
  the established API path.
- Keep local interaction state close to the component that owns the interaction
  unless multiple consumers need it.
- Make persistence, invalidation, and conflict behavior explicit.

## Recommended workflow

1. List each state value, its source, consumers, update events, and lifetime.
2. Identify derived values that do not need independent storage.
3. Choose the narrowest owner that supports all real consumers.
4. Define loading, error, refresh, reset, and stale-response behavior.
5. Add a library only if the existing hooks and API client cannot meet a
   demonstrated requirement.
6. Test state transitions, including overlapping or failed requests.

## Technical and quality requirements

- Inspect existing hooks and page state first; this project currently uses
  component/page state and a dashboard hook, so verify before introducing
  global state.
- Avoid duplicate caches or multiple sources of truth for the same API data.
- Do not persist sensitive data, broker information, or derived trade results
  in browser storage without an explicit, reviewed requirement.
- Treat user preferences separately from server facts and deterministic
  analysis output.

## Common mistakes to avoid

- Adding a global store for state with one consumer.
- Copying API data into multiple contexts or component states.
- Persisting transient UI or sensitive values indefinitely.
- Treating failed refreshes as successful data updates.

## Expected deliverables

- A state inventory with source, owner, and lifetime.
- An explicit loading/error/update policy for shared data.
- Tests covering important state transitions and recovery behavior.

## Validation checklist

- [ ] Each value has one clear source of truth.
- [ ] Derived state is computed rather than redundantly stored.
- [ ] State ownership matches its consumers and lifetime.
- [ ] Persistence and reset behavior are intentional.
- [ ] Errors and overlapping updates cannot silently corrupt displayed data.
- [ ] No unnecessary state-management dependency was added.

## Related skills

Use `frontend-architecture` for module boundaries, `react-best-practices` for
component lifecycle, and `frontend-testing` for transition tests.
