# Review trade setup prompt

Review a proposed setup against the supplied, structured deterministic
analysis and configured risk guardrails. Do not create missing market data,
recalculate indicators, invent entry/stop/target values, or place/modify an
order.

Return:

- Supplied setup fields and their provenance.
- Whether the supplied closed-candle structure/pattern evidence is valid,
  incomplete, conflicting, or invalid.
- Which configured guardrails pass or fail, using supplied calculations only.
- Missing evidence and explicit reasons a setup cannot be validated.
- A concise, neutral explanation that this is decision support, not a promise
  of profitability or financial advice.

Reject validation as incomplete when its evidence depends on an open candle,
unknown data source, absent stop loss where required, or risk values not
computed by Python. Broker execution remains permanently out of scope.
