# Precision Paper — Approved Visual Direction

## Approval

Direction A — Precision Paper — was selected during Phase 12 discovery.

This direction is the single visual identity for later implementation phases.
It becomes a system of hierarchy, behavior, and semantic meaning rather than a
palette-only theme.

## Design philosophy

Precision Paper is a calm, medium-light analytical workspace inspired by a
precision instrument and a review desk. It should help an experienced analyst
read market structure, distinguish evidence quality, and review decisions
without visual noise or execution cues.

The product should feel:

- Accurate and composed.
- Technical but not machine-like.
- Focused and motivating.
- Serious enough for daily review.
- Distinct from a generic AI dashboard.

## Visual system

### Light theme

- Canvas: warm white.
- Primary surfaces: soft off-white.
- Raised surfaces: pale neutral with thin borders.
- Text: charcoal.
- Muted text: medium neutral gray.
- Constructive/accent: restrained muted teal.
- Negative/warning: muted low-saturation red and amber.
- Pattern zones: one distinct neutralized color per SMC concept, with labels and
  shapes as the primary identification method.

Blue is not a primary brand or navigation accent.

### Dark theme

Dark mode is a complementary high-contrast theme, not the default identity.
It uses the same semantic roles and spacing:

- Canvas: deep neutral, not pure black.
- Surfaces: layered graphite.
- Text: warm near-white.
- Muted text: accessible mid-gray.
- Teal, red, amber, and pattern-zone colors remain recognizable but meet
  contrast requirements.

## Typography

Use a compact geometric or humanist sans-serif for interface text. A tabular
monospace face is used for:

- Currency and price values.
- Timestamps.
- Symbol IDs.
- Timeframes.
- Setup IDs.
- Scanner and metric values.

The hierarchy is driven by weight and spacing rather than oversized display
type.

## Hierarchy and layout

- A persistent sidebar identifies broad workspace areas.
- A slim top bar identifies the current page and read-only connection state.
- Page headings are concise and provide only the relevant action.
- Cards group related data, while thin separators join dense evidence lists.
- Pair analysis places the chart at the visual center.
- Evidence, timeframe, risk, and lifecycle information appears in adjacent or
  drill-down surfaces instead of competing with the chart.
- Setup review uses a full detail surface, with a review/risk panel and optional
  grounded explanation.

## Navigation

Use a combination of:

- Persistent sidebar pages.
- A restrained top workspace utility area.
- Full-page navigation for major areas.
- Side panels or focused detail regions for setup evidence and journal review.

## Component character

- Crisp, thin borders.
- Low to medium radii.
- Very restrained shadows.
- Small chips and badges with explicit text.
- Compact buttons with clear labels and icons.
- Table rows with stable alignment and hover/focus feedback.
- Read-only and execution-free messages remain visible.

## Chart styling

- Pale or neutral chart canvas depending on theme.
- Subtle grid lines.
- Text-visible symbols for swings and structural breaks.
- Dotted or thin boundaries for price zones.
- Semi-transparent zone fills used as context, never as the only evidence.
- Explicit legend and data/evidence summary.
- Candle values remain traceable to closed broker data.
- Open candles are never presented as confirmed.

## Whitespace and density

Precision Paper uses moderate information density:

- Compact modules, but not terminal compression.
- 8px-based spacing with clear grouping.
- Short page titles and restrained decoration.
- Larger spacing between unlike content domains.
- Tables remain scannable and do not rely on full-width colored fills.

## Responsive behavior

Desktop is primary. Existing 1200, 900, and 640px breakpoints are starting
points, not final design rules:

- The sidebar collapses only after content cannot remain usable.
- Scanner tables use intentional bounded horizontal scrolling.
- Pair-analysis evidence moves below the chart when columns become too narrow.
- Chart controls remain visible and reachable.
- Setup history becomes a bounded horizontal or stacked review surface.
- Primary evidence and read-only warnings are never hidden.

## Advantages

- Strongest fit for a medium-light, calm trading workspace.
- Low cognitive fatigue during long review sessions.
- Clear hierarchy for dense evidence.
- Strong theme consistency.
- Well suited to keyboard, focus, zoom, and non-color cues.

## Tradeoffs

- Must use typography and structure rather than dramatic effects.
- May initially feel reserved if spacing or contrast is too weak.
- Requires a disciplined semantic color system to avoid ambiguous state.

## Reference

A static visual reference is provided at
[precision-paper-preview.svg](./precision-paper-preview.svg).
