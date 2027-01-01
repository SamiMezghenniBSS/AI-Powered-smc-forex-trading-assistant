---
name: ui-ux-designer
description: Discover user goals and improve product flows, information architecture, and interaction design without assuming a visual identity.
---

# UI/UX designer

## Purpose and scope

Guide product discovery and interaction design for existing or proposed user
workflows. Focus on users, tasks, information hierarchy, and usability. Delegate
visual identity choices to `visual-design` and reusable UI rules to
`design-system`.

## When to activate

- A user requests a UX audit, workflow redesign, navigation change, or new
  product experience.
- Requirements are incomplete and user goals or interaction constraints need
  clarification.
- Before visual directions are proposed for an existing product.

## Core principles

- Understand the current product, audience, screens, and actual capabilities
  before recommending a different experience.
- Ask the user about goals, priorities, constraints, and visual preferences;
  do not infer a brand identity from the current UI alone.
- Design from user tasks and evidence, not from component trends.
- Keep interaction behavior honest about loading, unavailable data, errors,
  permissions, and read-only operations.

## Recommended workflow

1. Inspect the current screens, navigation, component patterns, and API-backed
   tasks. Separate current behavior from ideas.
2. Interview the user about audience, top tasks, pain points, device context,
   content priority, constraints, and desired visual direction.
3. Summarize the problem and confirm the intended outcome when answers change
   scope materially.
4. Map task flows and information hierarchy; identify decision points and
   failure or empty states.
5. Present UX alternatives with tradeoffs before implementation. Use
   `visual-design` for appearance options and wait for explicit direction
   approval when visual identity is involved.
6. Define testable acceptance criteria and only then hand off or implement the
   approved scope.

## Technical and quality requirements

- Tie recommendations to observed screens, source behavior, or user statements;
  label assumptions that remain unverified.
- Preserve existing business rules, API contracts, and user data unless the
  user explicitly approves a change.
- Include keyboard, assistive-technology, responsive, error, and empty-state
  implications in proposed flows; use `web-accessibility` for detailed checks.
- Prefer small, reversible changes and measurable usability criteria.

## Common mistakes to avoid

- Starting with a color palette or trendy layout before learning the user's
  goals and preferences.
- Treating a mockup, current visual style, or developer assumption as user
  research.
- Designing a path that implies a broker action or market fact the application
  does not support.
- Hiding errors, uncertainty, or unavailable data to make a flow look simpler.

## Expected deliverables

- A short discovery summary with known facts, open questions, and assumptions.
- User-task flows, information hierarchy, and UX alternatives with tradeoffs.
- Approved-scope acceptance criteria and interaction-state requirements.

## Validation checklist

- [ ] Current screens and capabilities were inspected first.
- [ ] User goals and constraints were elicited rather than guessed.
- [ ] Visual preferences were asked about before visual identity proposals.
- [ ] Alternatives and tradeoffs were shown before implementation.
- [ ] API, business, accessibility, and responsive implications are explicit.
- [ ] No implementation begins before required approval.

## Related skills

Use `visual-design` for visual directions, `design-system` for reusable UI
rules, `responsive-web-design` for viewport behavior, and
`web-accessibility` for accessibility evaluation.
