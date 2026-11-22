# B-05 — Fee drag, and the missing benchmark row

The EDA report made one point very clearly: since the 2026 AMFI restructure, the
headline "base" expense ratio is not what you pay. The four components — base,
brokerage, transaction cost and statutory levies — sum exactly to *Total TER*.
Using base TER alone would have understated a typical Regular plan by about
0.53 percentage points, roughly a quarter of the true cost. So the engine reads
only `total_ter_pct` from the contract, and only for the plan the investor
actually holds.

The contract stores TER in percent (e.g. `1.35` means 1.35%). My adapter divides
by 100, so the engine works in fractions. That tripped me up once: I briefly had
a `weighted_ter` of 1.35, which would mean a 135% annual fee. A unit test with a
golden answer of 0.016 for a 50/50 mix of a 0.69% Direct plan and a 2.35% Regular
plan caught it immediately (the fixture values are 0.69 and 1.35, so my test
uses those: the weighted answer is 1.02% = 0.0102). The committed golden test
uses two schemes worth ₹100,000 each with TERs of 1.0% and 2.2%, giving 1.6%,
₹3,200 a year, and ₹2,000 a year more than the benchmark.

I do not forecast returns. The projection is deliberately narrow: if the value
stayed flat and gross return were 0%, what would the fees cost over 10 and 20
years? The answer is `value × (1 − (1 − TER)^n)`. On ₹200,000 at 1.6% that is
about ₹29,700 over ten years. It is a cost illustration, not a prediction, and
the doc says so in capital letters.

The gap: the curated `ter` dataset in the v1.0 fixture has 30 rows — 15 schemes
times two plans — and **none of them is the benchmark fund**. So
`benchmark_ter()` returns `None`, and FEE is honestly unavailable when running
against the real fixtures. My synthetic provider does supply a benchmark TER,
so the formula itself is fully tested, and the test explicitly asserts that the
real-fixture path degrades gracefully rather than guessing. The smallest fix is
one row in `ter.parquet`; I have flagged it for Track A and in the final report
rather than papering over it.
