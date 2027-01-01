---
name: responsive-web-design
description: Adapt existing interfaces across viewport sizes, input modes, and content densities without losing task functionality.
---

# Responsive web design

## Purpose and scope

Design and verify layout behavior across screen widths, zoom levels, and input
contexts. This skill focuses on adaptation and content reflow, not visual
identity or interaction-flow discovery.

## When to activate

- A user requests mobile, tablet, or responsive improvements.
- A layout overflows, hides essential content, or becomes difficult to use at
  a target viewport.
- A chart, table, or multi-column workflow needs a narrow-screen strategy.

## Core principles

- Inspect the current layout and breakpoints; do not assume conventional device
  widths are the product's actual thresholds.
- Preserve task completion and important evidence at every supported size.
- Let content and interaction needs determine layout changes.
- Support touch and pointer use without making keyboard operation worse.

## Recommended workflow

1. Inventory existing CSS breakpoints and inspect representative pages at wide,
   medium, and narrow widths.
2. Identify actual overflow, truncation, density, and navigation problems.
3. Choose a content-preserving response: reflow, stack, scroll a bounded
   region, or expose a deliberate alternate view.
4. Keep primary actions, labels, warnings, and evidence discoverable.
5. Validate at intermediate widths and with long text, empty data, errors, and
   browser zoom.

## Technical and quality requirements

- Prefer fluid grids, flexible sizing, and content-based breakpoints over
  device-specific assumptions.
- Keep page-level scrolling distinct from intentional horizontal scrolling in
  data tables or chart toolbars.
- Ensure controls remain reachable and sufficiently sized for the actual input
  context; coordinate keyboard and assistive-technology checks with
  `web-accessibility`.
- Preserve chart axes, timestamps, table labels, and status meaning when
  adapting dense data.

## Common mistakes to avoid

- Simply shrinking desktop columns until text and controls become unusable.
- Hiding essential data or actions on mobile without an equivalent path.
- Adding a breakpoint without checking the content around that width.
- Treating one phone screenshot as proof of responsive behavior.

## Expected deliverables

- A viewport audit of current breakpoints and affected content.
- A content-preserving responsive behavior specification.
- Focused implementation and verification notes for representative widths.

## Validation checklist

- [ ] Existing breakpoints and layouts were inspected first.
- [ ] No essential content or action disappears at narrow widths.
- [ ] Tables and charts remain interpretable and operable.
- [ ] Intermediate widths, long labels, and zoom are checked.
- [ ] Keyboard and touch use remain supported.
- [ ] Overflow is intentional, bounded, and discoverable.

## Related skills

Use `ui-ux-designer` for task priorities, `visual-design` for appearance,
`web-accessibility` for input and assistive technology, and
`frontend-testing` for repeatable viewport checks.
