---
name: visual-design
description: Develop and compare user-approved visual directions, including color, typography, density, and component appearance.
---

# Visual design

## Purpose and scope

Shape the appearance and visual hierarchy of a product after its audience,
goals, and constraints are understood. This skill owns visual direction and
presentation, not discovery interview design or token governance.

## When to activate

- The user asks for visual redesign, art direction, styling, or a comparison of
  visual treatments.
- An approved UX flow needs a coherent visual direction.
- A page needs visual hierarchy without changing its business behavior.

## Core principles

- Ask about existing brand constraints and preferred or unwanted styles before
  proposing a new identity.
- Present multiple distinct directions; describe mood, hierarchy, color roles,
  typography character, density, and tradeoffs without presenting guesses as
  user preferences.
- Treat color and shape as meaning-bearing, especially for market direction,
  risk, warnings, and data status.
- Keep chart data, domain meaning, and user-proposed values visually distinct.

## Recommended workflow

1. Inspect current UI, CSS variables, component states, and existing brand
   assets.
2. Ask the user about visual preferences, references, constraints, and
   accessibility expectations.
3. Prepare at least two differentiated visual directions with rationale and
   consequences for dense data, tables, charts, and small screens.
4. Request explicit approval of one direction before changing styling or
   creating production UI.
5. Translate the approved direction into a small visual specification; use
   `design-system` to formalize reusable tokens and components.
6. Compare the implementation with the approved direction at representative
   viewport sizes.

## Technical and quality requirements

- Define semantic roles for colors (for example, positive, negative, warning,
  neutral) rather than assigning meaning only by hue.
- Check text/background contrast and do not rely on color alone to convey
  status; see `web-accessibility`.
- Preserve information density appropriate to the task and avoid decorative
  effects that weaken legibility.
- Make approved visual choices reproducible through existing CSS or component
  conventions rather than one-off unexplained values.

## Common mistakes to avoid

- Choosing a palette, font, or layout before the user has expressed
  preferences.
- Offering several nearly identical options instead of meaningful directions.
- Using bullish/bearish color alone to communicate financial evidence.
- Applying a visual trend without checking real content, charts, error states,
  and responsive layouts.

## Expected deliverables

- A concise visual-direction comparison with strengths and tradeoffs.
- The approved direction's hierarchy, semantic color roles, typography
  character, and density guidance.
- A review of representative screens against the approved direction.

## Validation checklist

- [ ] Current visual assets and styles were inspected.
- [ ] User preferences and constraints were requested.
- [ ] Multiple meaningfully different options were presented.
- [ ] Explicit approval was received before implementation.
- [ ] Visual states remain legible without color-only cues.
- [ ] Charts, dense tables, empty states, and small viewports were considered.

## Related skills

Use `ui-ux-designer` for task discovery, `design-system` for durable visual
tokens, `responsive-web-design` for viewport adaptation, and
`web-accessibility` for contrast and interaction verification.
