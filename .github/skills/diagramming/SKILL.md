---
name: diagramming
description: Create maintainable architecture and UML diagrams whose nodes, relationships, and sequence are verified against implementation.
---

# Diagramming

## Purpose and scope

Specify and produce diagrams that make a verified system or behavior easier to
understand. This skill owns diagram semantics and correctness, not architectural
discovery or visual identity.

## When to activate

- The final documentation phase needs architecture, sequence, component, or
  data-model diagrams.
- A user requests a UML or system diagram based on the current implementation.
- A diagram is difficult to maintain or conflicts with source behavior.

## Core principles

- Every node, relationship, and sequence must have code or configuration
  evidence.
- Choose the smallest diagram type that communicates the intended question.
- Make boundaries and optionality visible; avoid implied runtime details.
- Treat diagrams as maintained documentation that must evolve with source.

## Recommended workflow

1. State the question the diagram should answer and its intended audience.
2. Gather authoritative evidence for nodes, edges, direction, and ordering.
3. Select an appropriate form: context/container, component, sequence, class,
   or entity relationship.
4. Draft with clear names, boundaries, and minimal crossing lines.
5. Link or annotate the evidence and mark ambiguous or planned elements.
6. Render or syntax-check the diagram using repository-supported tooling.

## Technical and quality requirements

- Prefer the diagram notation already supported in the repository; use Mermaid
  only when the target renderer supports it.
- Include labels for protocols, calls, ownership, or optional behavior when
  omission would mislead.
- Do not infer UML classes or database relations from naming alone.
- Add meaningful alt text or an adjacent text explanation when a diagram
  conveys information required to complete a task.
- Keep source and diagram in version control together where applicable.

## Common mistakes to avoid

- Drawing every source file instead of the relevant system boundaries.
- Adding a component, data store, or call that exists only in a proposed design.
- Using decorative notation that obscures direction or multiplicity.
- Leaving diagrams without a textual explanation or verification path.

## Expected deliverables

- A rendered or renderable diagram with an explicit scope and purpose.
- A short explanation of important relationships and any exclusions.
- Evidence references and a validation result for the chosen notation.

## Validation checklist

- [ ] Documentation phase gate is satisfied.
- [ ] Diagram type fits the question.
- [ ] Nodes, edges, directions, and labels match source evidence.
- [ ] Optional, planned, and uncertain elements are clearly distinguished.
- [ ] Diagram syntax renders in the intended environment.
- [ ] A textual summary makes essential information accessible.

## Related skills

Use `software-architecture-documentation` for architectural discovery,
`database-documentation` for entity relationships, and
`technical-writing` for context and explanation.
