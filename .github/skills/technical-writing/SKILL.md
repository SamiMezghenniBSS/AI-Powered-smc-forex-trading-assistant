---
name: technical-writing
description: Write precise, audience-aware product and developer documentation from verified project behavior.
---

# Technical writing

## Purpose and scope

Turn verified technical behavior into usable prose for the intended reader.
This skill covers clarity, structure, terminology, and editorial quality; it
does not independently establish architecture or API facts.

## When to activate

- The project has entered its final documentation phase after the frontend
  redesign is complete and approved.
- A user explicitly requests product, operator, or developer documentation.
- Existing technical prose needs correction against verified implementation.

## Core principles

- Verify claims against source code, tests, schemas, and runtime configuration.
- Make audience and task explicit before choosing depth or vocabulary.
- Separate implemented behavior, configured behavior, limitations, and plans.
- Use direct language, stable terminology, and actionable examples.

## Recommended workflow

1. Establish audience, purpose, prerequisites, and expected reader task.
2. Collect source evidence and identify facts that remain ambiguous.
3. Outline content around the reader's task; answer prerequisites before
   procedures.
4. Draft with precise names, units, defaults, and failure behavior.
5. Link to authoritative source or companion docs where useful.
6. Verify every command, example, and claim against current implementation.

## Technical and quality requirements

- Do not infer behavior from names or comments when executable source disagrees.
- Label examples, assumptions, unsupported behavior, and planned features
  clearly.
- Keep secrets, live account details, and private provider payloads out of
  examples.
- Use code formatting for exact identifiers and preserve repository naming.
- Coordinate source discovery with `software-architecture-documentation`,
  `api-documentation`, and `database-documentation` as the topic requires.

## Common mistakes to avoid

- Describing an intended design as if it were implemented.
- Copying stale instructions without checking commands or configuration.
- Using vague claims such as "secure" or "real-time" without evidence and
  scope.
- Duplicating detailed reference material across multiple documents.

## Expected deliverables

- Audience-appropriate documentation with verified claims and working links.
- A concise list of ambiguities or missing implementation evidence.
- A final review checklist or command results where applicable.

## Validation checklist

- [ ] Documentation phase gate is satisfied.
- [ ] Audience and purpose are clear.
- [ ] Claims were checked against executable source and tests.
- [ ] Implemented, limited, and planned behavior are distinct.
- [ ] Examples are safe and reproducible.
- [ ] Links, identifiers, and commands were checked.

## Related skills

Use `software-architecture-documentation` for system structure,
`diagramming` for technical diagrams, `api-documentation` for HTTP contracts,
and `database-documentation` for persistence details.
