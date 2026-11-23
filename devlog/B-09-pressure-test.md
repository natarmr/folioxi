# B-09 — Twelve fake portfolios, and the numbers that embarrassed me

I built 12 synthetic portfolios and printed their stats with one command. All
the values are invented; no real CAS touches this. The set covers clearly good,
clearly bad and genuinely awkward cases: a diversified four-fund portfolio,
eight near-identical large caps, a single SIP installment, heavy redemptions,
one index fund, two index funds, a single active fund, a concentrated fund, two
Regular plans, a volatile fund, an unmapped scheme, and a fully redeemed
portfolio.

The first run was a catalogue of mistakes, which is exactly why I wanted it.

- Almost every RET was pinned at 1 or 99. The cause: I had generated 24 monthly
  SIPs from November 2025, so roughly half were dated *after* the valuation date.
  Twelve purchases fixed it.
- The "good" portfolio scored DIV 21. Two of its four funds had identical
  holdings by accident. Distinct stock subsets lifted it to 70.
- Every RSK was 99. I had damped the synthetic NAV volatility by 45% while
  trying to calm the benchmark path, and forgot to restore the scheme histories.
- The "high fee" portfolio scored FEE 83. With a slope of 1,000, one extra
  percentage point of TER cost only ten points. Raising the slope to 3,000 put
  it at 52 and gave it the "The Fee Payer" archetype.
- "SIP Machine" appeared on concentrated, volatile and high-fee portfolios
  because it was checked too early in the priority list.
- A fully redeemed portfolio scored 77 (gold) on leftover realised return and
  SIP discipline. It now produces blank stats and "No Open Holdings".
- A single volatile fund was labelled "The Concentrator" because CON was checked
  before RSK. I swapped the order so RSK wins; both signals are still in the
  analytics.

The final table reads the way I hope a reader expects: diversified beats
overlapper on DIV (70 vs 20), two identical index funds get DIV 2, the volatile
fund gets RSK 1, the concentrated fund CON 29, the Regular-plan portfolio FEE 33,
the brand-new SIP DSC 59, heavy redemptions RET 1. The two empty portfolios are
flagged rather than scored.

Two odd-but-correct results I left alone: a single index fund scores 89 and is
labelled "The All-Rounder" (health outranks composition), and the synthetic
benchmark sometimes falls over a year despite positive drift. Both are
documented rather than massaged.
