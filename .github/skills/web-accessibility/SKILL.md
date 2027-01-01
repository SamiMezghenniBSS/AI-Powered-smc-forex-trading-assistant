---
name: web-accessibility
description: Evaluate and improve web semantics, keyboard interaction, contrast, assistive-technology support, and accessible feedback.
---

# Web accessibility

## Purpose and scope

Make frontend behavior perceivable, operable, understandable, and robust for
people using different abilities and input or assistive technologies. This
skill owns accessibility evaluation, not general responsive layout or visual
identity.

## When to activate

- A user requests an accessibility audit or accessible implementation.
- New controls, forms, navigation, charts, status messages, or dialogs are
  introduced.
- A visual or responsive change affects focus, contrast, motion, or reading
  order.

## Core principles

- Treat accessibility as a design and implementation constraint from the
  beginning, not as a final overlay.
- Prefer native semantic HTML before adding ARIA.
- Keep the DOM reading order aligned with the visual and task order.
- Target WCAG 2.2 AA unless the project or user specifies another standard;
  report scope and unverified criteria honestly.

## Recommended workflow

1. Inspect the page structure, controls, accessible names, focus behavior, and
   status/error feedback.
2. Walk every task using keyboard only; inspect focus visibility and order.
3. Check semantic headings, landmarks, labels, table structure, and live
   feedback.
4. Measure contrast for text, controls, focus indicators, and status colors.
5. Test reduced motion, zoom/reflow, and a screen-reader-friendly reading
   sequence.
6. Combine automated checks with manual review; record limits and remaining
   issues.

## Technical and quality requirements

- Every interactive element needs a meaningful accessible name and keyboard
  operation; do not use clickable non-semantic containers where a button or
  link fits.
- Associate form labels and instructions programmatically; communicate errors
  in text and connect them to their fields.
- Do not convey direction, risk, or data quality by color alone.
- Provide non-visual context for complex chart evidence or an equivalent
  structured summary; use `chart-data-visualization` for chart semantics.
- Respect reduced-motion preferences and avoid focus loss during updates.

## Common mistakes to avoid

- Adding redundant or incorrect ARIA to native controls.
- Removing outlines without a visible replacement.
- Relying on color, hover, or visual position as the only signal.
- Treating a passing automated scan as proof of WCAG conformance.

## Expected deliverables

- A prioritized findings list with affected controls, impact, and evidence.
- Accessible semantics and interaction requirements for changed UI.
- Manual and automated validation results with known limitations.

## Validation checklist

- [ ] Keyboard-only navigation and focus visibility were checked.
- [ ] Headings, landmarks, labels, and names are meaningful.
- [ ] Errors, loading, and changing status are announced appropriately.
- [ ] Contrast and non-color status cues were evaluated.
- [ ] Zoom, reflow, reduced motion, and chart alternatives were considered.
- [ ] Claims of conformance match the actual tests performed.

## Related skills

Use `responsive-web-design` for viewport adaptation, `visual-design` for
semantic visual roles, `frontend-testing` for behavior checks, and
`chart-data-visualization` for accessible chart alternatives.
