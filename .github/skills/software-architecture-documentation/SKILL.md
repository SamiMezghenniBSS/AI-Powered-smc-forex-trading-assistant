---
name: software-architecture-documentation
description: Document the architecture that exists in source code, including boundaries, dependencies, data flow, and operational constraints.
---

# Software architecture documentation

## Purpose and scope

Describe verified system structure and runtime relationships for developers
and operators. Capture what exists, not what would be desirable; use
`diagramming` for diagram syntax and `technical-writing` for audience and
editorial structure.

## When to activate

- During the final documentation phase, after the frontend redesign is
  complete and approved.
- A user requests architecture documentation or a source-verified system
  overview.
- An architectural change needs its maintained documentation updated as part
  of an approved documentation task.

## Core principles

- Derive architecture from source, manifests, tests, and deployment
  configuration.
- Describe responsibilities and actual dependency direction, not just folder
  names.
- Distinguish runtime components, optional services, development tools, and
  future plans.
- Explain important boundaries and constraints in terms of observable
  behavior.

## Recommended workflow

1. Inventory entry points, package manifests, routes, services, providers,
   persistence, frontend modules, tests, and deployment files.
2. Trace one representative request or data flow across those boundaries.
3. Confirm dependencies and optional integrations from configuration and code.
4. Record architecture decisions only when supported by implementation or
   explicit repository documentation.
5. Add context/container and flow diagrams where they clarify verified
   relationships; see `diagramming`.
6. Review diagrams and prose against the source tree and label uncertainties.

## Technical and quality requirements

- Name source files and runtime components accurately; do not invent services,
  queues, migrations, endpoints, or architectural decisions.
- Distinguish existing database models from applied production schema or
  migrations.
- Describe the frontend and backend only to the level verified by current
  source.
- Preserve project constraints such as native Windows MT5 read-only access,
  provider interfaces, deterministic calculations, and optional Redis when
  present in implementation.
- Keep diagrams maintainable and consistent with the written description.

## Common mistakes to avoid

- Equating a package folder with a deployed service.
- Claiming a database migration strategy without migration evidence.
- Documenting a planned module as an active runtime dependency.
- Drawing a high-level diagram that contradicts route or service call flow.

## Expected deliverables

- A source-verified system overview and component responsibility map.
- A representative data-flow description and diagrams where useful.
- A list of ambiguous or undocumented details and their evidence sources.

## Validation checklist

- [ ] Documentation phase gate is satisfied.
- [ ] Entry points, manifests, configuration, and tests were inspected.
- [ ] Every component and edge in a diagram has implementation evidence.
- [ ] Optional and planned components are labeled correctly.
- [ ] Data and persistence boundaries match code.
- [ ] Open questions and unsupported claims are visible.

## Related skills

Use `technical-writing` for reader-focused prose, `diagramming` for diagram
quality, `api-documentation` for HTTP behavior, and
`database-documentation` for stored data.
