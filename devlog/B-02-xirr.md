# B-02 — XIRR, or how a simple return became the hardest number

XIRR sounds like a footnote: find the annual rate that makes a set of dated cash
flows add to zero. In practice it was the part with the most wrong turns.

The formula is `Σ cf_i / (1+r)^((day_i − day_0)/365) = 0`. Money into the fund is
negative, money out is positive, and the value of what you still hold is a final
positive flow. My first solver was Newton-Raphson with a 10% guess. It worked on
the tidy examples and then misbehaved everywhere else: it stepped outside
`r > -1`, divided by a near-zero derivative, and generally behaved like a method
that assumes it starts close to the answer. I kept Newton — but only as an
*independent cross-check* — and made the production solver a fixed grid scan
followed by bisection. The NPV function is monotonically decreasing when flows
change sign, so there is at most one root and bisection cannot diverge. On 100
random flow sets, the two solvers agree to within 1e-6 in at least 80 cases.

The edge cases were the interesting part:

- All-negative flows (you never got money back and hold nothing): no root. We
  return `rate = None` with a reason, not a number.
- All-positive flows: same.
- One flow, or no flows: no time value to solve. I actually crashed here once
  because `min()` got an empty sequence from a portfolio whose only fund was
  unmapped. Fixed with an explicit empty check.
- All flows on the same day: only `r = 0` makes the sum balance, so we return 0.
- A 9-day investment: arithmetically valid, unstable, so we attach a warning
  rather than a silent extreme rate.

My most embarrassing moment was in the first pressure run: almost every
portfolio showed a 47% XIRR. The code was right; my *test data* had 24 monthly
SIPs starting in November 2025, so half the purchases were dated after the
valuation date. The solver was valuing future money. Cutting to 12 purchases
fixed it. That is now a lesson I keep in the back of my head: before blaming the
solver, plot the dates.

Golden values are locked in: −1,000 on 1 Jan 2025 and +1,100 on 1 Jan 2026 must
give exactly 0.10, and the NPV at the solved rate must be ~0.
