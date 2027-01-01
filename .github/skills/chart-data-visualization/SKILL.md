---
name: chart-data-visualization
description: Present time-series and analytical data accurately, accessibly, and without altering the meaning of backend evidence.
---

# Chart data visualization

## Purpose and scope

Design and implement frontend visualizations and summaries for structured
analytical data. This skill governs faithful presentation and interaction; it
does not determine market events, indicators, trade validity, or risk.

## When to activate

- A chart, time-series view, marker, tooltip, or analytical summary is added or
  changed.
- Users need to compare a series or inspect evidence over time.
- A chart's scaling, timestamps, missing values, or accessible alternative
  needs review.

## Core principles

- Treat validated backend output as the source of truth; never create or
  recalculate market facts in the browser.
- Preserve timestamps, symbol/timeframe, provenance, closed-candle status, and
  unavailable states when displaying results.
- Use scales, labels, and annotations that expose rather than conceal
  uncertainty or data gaps.
- Provide a useful non-visual representation of important chart information.

## Recommended workflow

1. Inspect the response types and trace each plotted value to its source field.
2. Verify timestamp timezone, ordering, units, gaps, and null/unavailable
   semantics before mapping data.
3. Select a chart form appropriate to the comparison and user task.
4. Define axes, labels, legend, tooltips, status annotations, and empty/error
   states.
5. Add a table or text summary for key values and events.
6. Test representative data, missing intervals, boundaries, and responsive
   behavior.

## Technical and quality requirements

- Follow the existing `lightweight-charts` integration and its installed API;
  do not introduce a second chart framework without explicit need.
- Keep transformations deterministic and presentation-only.
- Do not interpolate missing prices or imply that an open candle is closed.
- Keep units and timezone visible; avoid misleading axis truncation or
  inconsistent scales.
- Use text, shape, or position in addition to color for event meaning; use
  `web-accessibility` for detailed alternative and keyboard checks.

## Common mistakes to avoid

- Calculating a new indicator, setup, or risk value from chart data in the
  frontend.
- Filling gaps, smoothing values, or inventing timestamps without disclosure.
- Omitting source/timeframe context from a plot.
- Treating color or a hover-only tooltip as the only way to access evidence.

## Expected deliverables

- A traceable mapping from API fields to visual marks and labels.
- Chart interaction and accessible-summary behavior.
- Focused fixtures and test results for normal and incomplete data.

## Validation checklist

- [ ] Every displayed numeric fact maps to supplied typed data.
- [ ] Units, timestamps, timezone, and source context are clear.
- [ ] Gaps and unavailable states are preserved.
- [ ] Axes and scales do not mislead.
- [ ] Key evidence is available without relying on color or hover alone.
- [ ] Chart behavior is tested with representative and incomplete fixtures.

## Related skills

Use `frontend-architecture` for data boundaries, `frontend-testing` for
verification, `web-accessibility` for accessible chart alternatives, and
`react-best-practices` for component behavior.
