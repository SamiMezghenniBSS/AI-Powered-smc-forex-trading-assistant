---
name: risk-management
description: Implement deterministic, configurable risk guardrails in Python and validate supplied risk results without presenting example limits as profitable settings.
---

# Risk guardrails

## Scope and responsibilities

Use for configuration validation and future deterministic risk calculations.
Keep numeric calculations in Python, report inputs/units, and do not ask an LLM
to size positions or invent pip values.

## Technical definitions

- The YAML limits are configurable operational examples, not optimized
  strategy parameters, guarantees, or advice.
- For supplied equity `E` and configured percentage `p`, a simple monetary
  risk ceiling is `E * p / 100`, using the same currency units.
- Position size requires a verified stop distance, contract specification,
  pip/tick value, and account currency conversion. If any are missing, do not
  guess a size.
- A stop-loss requirement means missing stop data fails validation; it does not
  authorize placing an order.

## Validation rules

- Reject non-finite/negative amounts, invalid percentages, and inconsistent
  daily/weekly ceilings.
- Check per-trade, daily, weekly, and open-position caps independently and
  identify the exact failed guardrail.
- Avoid double counting exposures unless the product defines that behavior.
- Never call broker execution functionality; read-only operation is absolute.

## Example

With supplied equity `10,000` and an example risk cap `0.5%`, the ceiling is
`50` in the account currency. Without a verified pip value and stop distance,
return “position size unavailable” rather than estimating lots.
