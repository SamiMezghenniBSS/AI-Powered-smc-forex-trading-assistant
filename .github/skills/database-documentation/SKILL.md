---
name: database-documentation
description: Document implemented database entities, constraints, relationships, access patterns, and verified schema-change mechanisms.
---

# Database documentation

## Purpose and scope

Describe the persistence model and access behavior that are present in code and
deployment configuration. This skill does not create schema, infer production
state, or prescribe a migration approach without evidence.

## When to activate

- During the final documentation phase after the frontend redesign is complete
  and approved.
- A user requests a data model, persistence overview, or database reference.
- A reviewed persistence change needs source-aligned documentation.

## Core principles

- Inspect ORM models, repositories, database settings, tests, and migration
  files as separate evidence sources.
- Distinguish model declarations, migration history, and deployed database
  state.
- Document relationships, constraints, indexes, nullability, and lifecycle
  only where defined.
- Do not expose private records, secrets, or real account data in examples.

## Recommended workflow

1. Enumerate model definitions, foreign keys, indexes, constraints, and
   repository operations.
2. Inspect migration/configuration files and determine what is explicitly
   supported.
3. Trace API/service persistence flows to identify write and read behavior.
4. Build an entity relationship diagram only from declared relations.
5. Document optional services and database requirements from configuration.
6. Flag missing migrations, ambiguous schema ownership, or unverifiable
   deployment state instead of filling gaps with assumptions.

## Technical and quality requirements

- Use exact table and column names, types, nullability, defaults, and
  constraints.
- Do not claim that a model has been applied to a database unless deployment or
  migration evidence confirms it.
- Identify transient or in-memory data separately from persisted records.
- Keep SQL examples read-only and use synthetic values unless a task explicitly
  requires a safe write example.
- Coordinate diagrams with `diagramming` and architecture with
  `software-architecture-documentation`.

## Common mistakes to avoid

- Treating ORM metadata as proof of the current production schema.
- Assuming a migration tool or migration history exists because a database is
  configured.
- Inferring foreign keys or cascades from names or application conventions.
- Describing all application state as persisted.

## Expected deliverables

- An entity/table reference grounded in declarations.
- A verified persistence flow and relationship diagram where useful.
- Explicit notes on schema rollout, migration gaps, and unknown deployed state.

## Validation checklist

- [ ] Documentation phase gate is satisfied.
- [ ] Models, repositories, configuration, tests, and migration files were
  inspected.
- [ ] Declared schema is distinguished from deployed schema.
- [ ] Relationships and constraints match source.
- [ ] Transient, optional, and persisted data are clearly separated.
- [ ] Examples use synthetic, non-sensitive values.

## Related skills

Use `software-architecture-documentation` for system context,
`diagramming` for entity diagrams, `api-documentation` for data contracts, and
`technical-writing` for readable reference material.
