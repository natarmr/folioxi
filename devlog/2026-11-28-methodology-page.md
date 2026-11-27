# 28 Nov 2026 — A place for the terms and the formulas

Added `/methodology`, a static page linked from the header and the report view.
It contains:

- each of the six stats with a plain-language paragraph, its inputs, the exact
  formula from `docs/SCORING.md`, and the caveat that matters for that stat;
- the overall weighting, renormalisation rule, tier bands and archetype priority;
- a 31-term glossary (NAV, ISIN, TER, XIRR, overlap, Direct vs Regular, IDCW,
  demat vs registrar statements, and so on);
- an explicit "what we cannot calculate (yet)" section: no RET/DSC without dated
  transactions, RSK is constant-current-weights volatility, and the numbers are
  descriptive, not advice.

I read the bundled Next.js guide for layouts/pages and `<Link>` first, per the
repo's Next.js agent rules. `npm run build` now emits three static routes
(`/`, `/methodology`, `/_not-found`), `npm run check:privacy` is green, and a
real browser check confirmed the page renders all six stat cards, four sections
and 31 glossary terms, and that the header link navigates to it.
