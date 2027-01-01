# Precision Paper Design System

This document defines the approved Precision Paper visual system. It is the
source of truth for implementation in later phases.

## 1. Design tokens

### Core colors

Use semantic tokens; do not use raw values directly in components.

| Token | Light | Dark | Purpose |
|---|---|---|---|
| `color.canvas` | `#F7F7F3` | `#111315` | Page background |
| `color.surface` | `#FFFFFF` | `#181B1E` | Cards and panels |
| `color.surfaceRaised` | `#FCFCF9` | `#1E2225` | Elevated surfaces |
| `color.surfaceInset` | `#F0F1ED` | `#141719` | Chart and input wells |
| `color.borderSubtle` | `#DEE1DB` | `#30363A` | Standard separators |
| `color.borderStrong` | `#B8BDB5` | `#4A5358` | Focused or emphasized borders |
| `color.textPrimary` | `#202421` | `#F1F3F0` | Primary text |
| `color.textSecondary` | `#5E665F` | `#B0B7B1` | Supporting text |
| `color.textMuted` | `#737A74` | `#929B94` | Labels and metadata |
| `color.brand` | `#467D70` | `#79B7A6` | Brand and constructive emphasis |
| `color.brandStrong` | `#315F54` | `#A0CFC1` | Primary action and selected state |
| `color.bullish` | `#397A62` | `#72B89C` | Constructive/bullish direction |
| `color.bearish` | `#9A5C5A` | `#D59A96` | Negative/bearish direction |
| `color.warning` | `#97743D` | `#D2B27A` | Pending, conflict, or caution |
| `color.info` | `#5F6F72` | `#A4B4B7` | Neutral information |
| `color.focus` | `#315F54` | `#A0CFC1` | Visible keyboard focus |

Muted red is an accent and semantic negative state, not a brand base color.

### SMC semantic colors

Use labels and shapes in addition to these colors:

| Pattern | Light | Dark | Visual rule |
|---|---|---|---|
| Swing high | `#997645` | `#D1B17B` | Amber circle above candle |
| Swing low | `#667875` | `#A4B5B2` | Slate-teal circle below candle |
| BOS | `#397A62` | `#72B89C` | Solid text/arrow; bullish or bearish based on direction |
| CHoCH | `#97743D` | `#D2B27A` | Dashed/text-labeled reversal break |
| Order block | `#6F7F9A` | `#AAB8CB` | Dotted boundaries and translucent zone |
| FVG | `#877A9A` | `#B8AAC9` | Dotted boundaries and translucent zone |
| Entry | `#315F54` | `#A0CFC1` | Solid proposed entry line |
| Stop loss | `#9A5C5A` | `#D59A96` | Dashed red line |
| Take profit | `#397A62` | `#72B89C` | Dashed green line |

No market direction may rely on color alone.

### Typography

- Interface: compact geometric or humanist sans-serif.
- Data: tabular monospace.
- Heading weight: `600` or `700`.
- Body weight: `400`.
- Strong data weight: `600`.
- Label weight: `500`.

Recommended scale:

| Token | Size |
|---|---:|
| `type.12` | 12px |
| `type.13` | 13px |
| `type.14` | 14px |
| `type.16` | 16px |
| `type.18` | 18px |
| `type.22` | 22px |
| `type.28` | 28px |

Use tabular numerals for all financial and review metrics.

### Spacing

Base unit: `4px`.

| Token | Value |
|---|---:|
| `space.1` | 4px |
| `space.2` | 8px |
| `space.3` | 12px |
| `space.4` | 16px |
| `space.5` | 20px |
| `space.6` | 24px |
| `space.7` | 32px |
| `space.8` | 40px |

### Radii

- `radius.control`: 6px.
- `radius.panel`: 8px.
- `radius.badge`: 4px.
- `radius.circle`: 999px.

### Elevation

Precision Paper uses low elevation.

- `shadow.panel`: `0 1px 2px rgba(32, 36, 33, 0.05)`.
- `shadow.popover`: `0 8px 24px rgba(32, 36, 33, 0.12)`.
- Dark surfaces may use a neutral 1px border rather than stronger shadow.

### Breakpoints

Existing breakpoints remain the implementation starting point:

- Wide: `> 1200px`.
- Medium: `<= 1200px`.
- Compact: `<= 900px`.
- Mobile fallback: `<= 640px`.

Final implementation should verify behavior at intermediate widths rather than
only these named ranges.

## 2. Interaction states

Every interactive component supports:

- Default.
- Hover.
- Active/pressed.
- Focus-visible.
- Disabled.
- Loading.
- Selected.
- Error or invalid when applicable.

Focus rings use `color.focus` plus an offset. Do not remove the browser outline
without a visible replacement.

Motion is purposeful and brief. Use transitions for state, drawer, and theme
changes; support `prefers-reduced-motion`.

## 3. Trading semantics

### Direction

- Bullish/long: positive semantic color, up/forward shape or text.
- Bearish/short: negative semantic color, down/back shape or text.
- Neutral/unknown: gray and explicit text.

### Candles

- Bullish candle: `color.bullish`.
- Bearish candle: `color.bearish`.
- Wicks use the corresponding direction color.
- Candle values are derived only from closed backend broker data.

### Structural annotations

- BOS and CHoCH use confirmation timestamps and text labels.
- Swing markers use symbols and text, not color alone.
- Order blocks use dotted boundaries plus zone fill.
- FVGs use dotted boundaries plus a separate zone fill.
- Entry, stop, and target lines use explicit titles and line styles.

### Status indicators

- Scanner running: positive/active badge plus text.
- Scanner stopped/disabled: neutral badge plus text.
- Detected: warning.
- Confirmed: positive.
- Rejected/invalidated: negative.
- Waiting/expired: warning or neutral according to the exact lifecycle state.
- MT5 disconnected: negative plus explicit text.

## 4. Theme behavior

- Persist a user's theme choice locally if the app already has a suitable
  preference mechanism.
- Default remains a product decision rather than implicit dark preference.
- Theme switching must not change the meaning of any market or risk state.
- Chart colors and zone fills must be remapped with the theme, not hard-coded
  to dark-only values.
