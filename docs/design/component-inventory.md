# Precision Paper Component Inventory

This inventory covers the existing shared UI and current pages. It is
prescriptive for Phase 13 implementation but does not authorize application
changes in this phase.

## Existing primitives

| Component | Current location | Precision Paper role |
|---|---|---|
| Badge | `frontend/src/components/ui.tsx` | Semantic status and compact labels |
| SectionTitle | `frontend/src/components/ui.tsx` | Consistent eyebrow, title, and action |
| LoadingState | `frontend/src/components/ui.tsx` | Minimal nonblocking status |
| ErrorState | `frontend/src/components/ui.tsx` | Error and retry state |
| EmptyState | `frontend/src/components/ui.tsx` | Explicit no-data state |
| Navigation | `frontend/src/components/Navigation.tsx` | Sidebar workspace navigation |
| MarketChart | `frontend/src/components/MarketChart.tsx` | Candle chart and SMC annotation surface |

## Global components

### App shell

- Left sidebar for workspace pages.
- Slim top bar for breadcrumb/context and connection status.
- Main content with consistent maximum width.
- Footer carries read-only and execution-free context.
- The read-only note remains visible and is not represented as a trading action.

### Buttons

- Primary: brand strong fill, only one primary action per section when possible.
- Secondary: surface fill with a strong border.
- Text: no heavy border; used for low-priority navigation.
- Icon: square control with a visible focus state and accessible name.
- Destructive: semantic negative state only for actual rejected or removed data.
- Disabled: reduced opacity and `aria-disabled`/native disabled semantics.

### Inputs

- Inset surface background.
- Stable border at rest.
- Brand focus border and visible focus ring.
- Explicit label and error association.
- Numeric values use right or tabular alignment where appropriate.

### Selects

- Compact control height.
- Native or existing select behavior is preferred unless custom behavior adds
  clear keyboard/accessibility value.
- Options are labeled with units or timeframe roles where needed.

### Navigation

- Sidebar items use icons plus labels on wide viewports.
- Active item uses a background, border/indicator, and `aria-current="page"`.
- Compact sidebar retains accessible names and tooltips.
- Top navigation supplies workspace context, not duplicate page navigation.

### Header

- Compact height.
- Breadcrumb or page title on the left.
- Connection and theme controls on the right.
- Read-only status remains text plus icon/color, never color alone.

## Data components

### Cards

- Surface background.
- Thin border.
- No heavy shadow.
- Section title, value, and optional detail aligned consistently.
- Avoid nested card-heavy layouts.

### Tables

- Header labels use compact uppercase type or clear small labels.
- Numeric cells use tabular numbers.
- Keep table rows stable and allow bounded horizontal scrolling.
- Status badges remain textually explicit.
- Hover and keyboard focus do not become the only state cue.

### Badges

| Tone | Usage |
|---|---|
| Positive | Bullish, confirmed, valid, connected |
| Negative | Bearish, rejected, invalid, disconnected |
| Warning | Waiting, conflict, pending, caution |
| Neutral | Unknown, stopped, no setup |
| Accent | AI explanation or informational pattern |

### Tabs

- Semantically native or accessible ARIA tab patterns.
- Focus order remains predictable.
- Active state uses underline/bar plus background or weight, not color alone.

## Feedback components

### Alerts

- Positive: valid state or completed task.
- Warning: conflict or review needed.
- Negative: failed request or invalid state.
- Neutral: backend unavailable or analysis not yet run.
- Alerts include visible text and, where appropriate, a retry action.

### Tooltips

- Supplement visible text; never contain essential chart or status information.
- Use text, keyboard focus, and hover behavior where supported.
- Trading zone labels remain in the chart legend or evidence summary.

### Empty states

- Explain why there is no result.
- State the next useful action.
- Do not suggest a trade or invent market data.

### Loading states

- Display concise text and restrained progress.
- Prevent duplicate actions when a request is running.
- Preserve existing content where refresh can happen without replacement.

### Error states

- State service or request failure clearly.
- Use explicit retry behavior.
- Preserve partial fulfilled data in the dashboard.

### Modals

Modals are not currently a core flow. If added for evidence or journal actions,
they must:

- Trap focus only while open.
- Return focus on close.
- Have a visible title and action labels.
- Preserve keyboard operation and theme contrast.

## Page-specific components

### Overview

- Status strip.
- Four-card metric grid.
- Pair snapshot table/list.
- Recent setup activity.
- Read-only notice.

### Scanner

- Scan controls and status.
- Search and filters.
- Dense scanner table.
- Setup status actions.
- Footnote clarifying that candidates are not trade signals.

### Pair analysis

- Analysis control row.
- Timeframe role cards.
- Conflict or confluence panel.
- Detected evidence list.
- Chart and chart toolbar.

### Setup details

- Setup history rail.
- Setup summary and evidence.
- Human review/risk panel.
- Lifecycle timeline.
- Optional grounded AI explanation.

### Settings

- Watchlist editor.
- Timeframe preferences.
- Read-only system information.
- Future trade-journal template entry point.

### Trade journal template

The dedicated page must remain a placeholder/template until feature
implementation is approved. Its initial structure should reserve:

- Trade or setup identity.
- Symbol and timeframe.
- Direction.
- Entry, stop, target, and risk/reward values.
- Thesis and invalidation narrative.
- Screenshot attachment placeholder.
- Review outcome.
- Follow-up notes and timestamp.
- Read-only or journaled-state indicator.
