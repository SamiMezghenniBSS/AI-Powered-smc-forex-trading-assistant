# Precision Paper UX Principles

## 1. Review, validate, record

The interface serves experienced discretionary review. It should help the
analyst understand evidence, validate a proposed idea, and prepare journal
notes. It must never imply that analysis is a broker action or guaranteed
outcome.

## 2. Evidence before action

Display source, timeframe, timestamp, and confirmation state before summary
claims. Closed-candle evidence is explicit. Open candles, stale data, and
missing provider evidence are never upgraded into confirmed patterns.

## 3. Read-only is always visible

The product remains analysis-only. Read-only language, review actions, and
“no order was sent” feedback must remain clear.

## 4. The chart is a working surface

Charts receive primary visual weight:

- Fast timeframe switching.
- Custom markers and zones.
- Text and shape as well as color.
- Closed-candle status.
- Adjacent evidence or a structured chart summary.

The browser does not recalculate market facts. Charts map backend data only.

## 5. Information density has hierarchy

Precision Paper is moderately dense:

- Group closely related evidence.
- Use cards only for independent decisions or summaries.
- Use separators for long lists of repeated evidence.
- Keep high-priority data above supporting metadata.

## 6. Calm does not mean vague

Use quiet surfaces, but keep:

- Status text.
- Action labels.
- Errors.
- Focus indicators.
- Read-only warnings.
- Data units.

Ambiguous status must be explicitly labeled.

## 7. Navigation follows workflow

The sidebar supports broad workspace movement:

- Overview.
- Scanner.
- Pair analysis.
- Setup details.
- Trade journal template, when implemented.
- Settings.

Full-page transitions are suitable for major areas. Drill-down is suitable for
evidence review and setup detail. A combination may be used when the detail
belongs to a focused task without replacing navigation context.

## 8. Theme parity

Light and dark themes must express the same:

- Visual hierarchy.
- Semantic meaning.
- Focus behavior.
- Trading symbols.
- Read-only state.
- Evidence provenance.

Theme switching changes presentation, not market interpretation.

## 9. Semantic color

Color is always secondary to text and shape:

- Bullish/long and bearish/short have labels and shape cues.
- BOS and CHoCH have text labels.
- Swings have above/below placement and SH/SL or equivalent text.
- Order blocks and FVGs use pattern names and zone boundaries.
- Entry, stop loss, and target use explicit line titles and styles.

## 10. Keyboard and assistive access

- Every task is keyboard reachable.
- Focus is visible and never removed.
- Labels and instructions are associated with controls.
- Table and chart summaries provide text alternatives.
- Status changes are announced when they are meaningful.
- Motion is restrained and honors reduced-motion preferences.

## 11. Responsive behavior protects evidence

Desktop is primary, but narrower layouts must preserve:

- Symbol and timeframe.
- Chart provenance.
- Primary setup status.
- Risk and conflict state.
- Read-only warnings.
- Next-user-action context.

Horizontal scrolling is bounded and intentional for wide tables. Essential
data is not hidden solely to reduce width.

## 12. Loading and failure are normal states

The interface must show:

- Loading only for the operation being performed.
- Partial service failures independently.
- Retry options where a request can recover.
- Empty states that explain what evidence is missing.
- Never-success-shaped fallback values.

## 13. Brand through behavior

Brand identity is expressed through:

- Consistent Precision Paper structure.
- The review-focused language.
- Compact technical typography.
- Disciplined use of accent and semantic color.
- A calm, work-oriented tone.

Brand personality must not come from decorative market animation or
broker/execution imagery.

## 14. Trade journal preparation

The future journal feature begins with a dedicated page template, not an
implementation in Phase 12. The template should remain compatible with:

- Setup and evidence identity.
- Entry, stop, target, and risk/reward.
- Direction and timeframe.
- Rationale and invalidation.
- Review outcome.
- Screenshot attachment.
- Follow-up notes.
- Export/report readiness.
