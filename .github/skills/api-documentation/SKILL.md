---
name: api-documentation
description: Document implemented HTTP endpoints, request and response schemas, status behavior, and safe usage examples.
---

# API documentation

## Purpose and scope

Describe the actual HTTP contract exposed by the application, including
validation and failure behavior. This skill documents the API; it does not
design new endpoints or infer contracts from frontend expectations.

## When to activate

- During the final documentation phase after the frontend redesign is complete
  and approved.
- A user requests endpoint reference, integration instructions, or verified
  OpenAPI documentation.
- An API contract changes and its approved documentation must be updated.

## Core principles

- Treat route definitions, dependencies, Pydantic schemas, tests, and generated
  OpenAPI as evidence.
- Document request/response fields, units, defaults, constraints, and status
  codes as implemented.
- Distinguish optional integrations and in-memory behavior from durable
  guarantees.
- Use safe, non-sensitive examples and clarify whether they are illustrative.

## Recommended workflow

1. Enumerate registered routers and route methods/paths from the application.
2. Trace each endpoint through dependencies and service logic to its response.
3. Inspect request/response schemas, validation errors, and tests.
4. Confirm authentication, availability, persistence, and provider assumptions
   rather than guessing.
5. Document normal, invalid, unavailable, and error responses where verified.
6. Compare prose with generated OpenAPI or focused endpoint tests.

## Technical and quality requirements

- Use exact paths, methods, schema names, types, and status codes.
- Explain timestamps, units, pagination, optional fields, and error shapes when
  the code establishes them.
- Do not publish real credentials, broker identifiers, or private market data.
- Do not claim order execution, guaranteed freshness, or persistence unless
  implemented and tested.
- Keep endpoint examples reproducible without secrets or a live broker.

## Common mistakes to avoid

- Copying a frontend type as the only evidence for a backend contract.
- Assuming every HTTP error uses one uniform response schema.
- Documenting planned endpoints or parameters as deployed behavior.
- Using generated docs without checking how the route is actually registered.

## Expected deliverables

- Endpoint reference grounded in registered routes and schemas.
- Safe request/response examples and error behavior.
- A list of contract ambiguities that require source or product clarification.

## Validation checklist

- [ ] Documentation phase gate is satisfied.
- [ ] Routes and router registration were inspected.
- [ ] Schemas, dependencies, service behavior, and tests were checked.
- [ ] Methods, paths, status codes, and field semantics are accurate.
- [ ] Examples contain no secrets and require no live trading integration.
- [ ] OpenAPI or focused tests agree with the documentation.

## Related skills

Use `software-architecture-documentation` for service boundaries,
`technical-writing` for reader-focused organization, and
`database-documentation` for persistence semantics.
