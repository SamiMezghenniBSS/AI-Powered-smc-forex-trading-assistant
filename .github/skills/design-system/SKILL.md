---
name: design-system
description: Establish and maintain reusable design tokens, component variants, and visual consistency from an approved product direction.
---

# Design system

## Purpose and scope

Translate an approved visual direction into reusable design decisions:
semantic tokens, component variants, and usage rules. Do not choose the
product's identity or redesign individual user flows; coordinate those with
`visual-design` and `ui-ux-designer`.

## When to activate

- An approved redesign needs shared colors, typography, spacing, or component
  conventions.
- Repeated UI elements are inconsistent or need governed variants.
- A team needs guidance for extending the current component library safely.

## Core principles

- Inspect existing CSS variables, shared components, and page-specific styles
  before adding a system.
- Prefer a small semantic vocabulary over a large catalog of arbitrary values.
- Keep component behavior and appearance rules distinct.
- Allow the system to evolve without forcing unrelated screens into a
  one-size-fits-all component.

## Recommended workflow

1. Inventory tokens, shared UI primitives, repeated patterns, and exceptions.
2. Confirm the approved visual direction and identify which existing choices
   should remain.
3. Define semantic tokens first, then map them to concrete values.
4. Specify component variants, states, and usage boundaries only where reuse
   is real.
5. Migrate one representative surface, then check neighboring screens for
   regressions.
6. Document token meaning, ownership, and an extension example.

## Technical and quality requirements

- Use semantic names such as `surface`, `text-muted`, `border-subtle`, and
  `status-warning`; keep raw values centralized where the current stack allows.
- Include default, hover, focus-visible, disabled, loading, error, and selected
  states when relevant.
- Preserve contrast and keyboard behavior; coordinate detailed checks with
  `web-accessibility`.
- Keep React components typed and aligned with existing patterns; do not add a
  styling framework without an explicit need and approval.

## Common mistakes to avoid

- Inventing a design system before users approve the visual direction.
- Creating tokens for one-off values with no shared semantic role.
- Building a large component catalog that the product does not use.
- Hiding accessibility or interaction requirements inside color tokens.

## Expected deliverables

- A token map with semantic roles and approved source values.
- Reusable component variants and state guidance tied to existing UI.
- A migration note listing intentionally retained exceptions.

## Validation checklist

- [ ] Existing shared styles and components were inventoried.
- [ ] Visual direction is approved.
- [ ] Tokens describe semantic roles, not just colors or dimensions.
- [ ] Component states include relevant interaction and feedback states.
- [ ] Changes are tested on representative existing screens.
- [ ] Exceptions and extension rules are understandable.

## Related skills

Use `visual-design` for appearance decisions, `frontend-architecture` for code
boundaries, `react-best-practices` for component implementation, and
`web-accessibility` for accessible states.
