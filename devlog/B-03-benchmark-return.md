# B-03 — Comparing against a benchmark using your own cash flows

A return number alone is hard to read. Is 9% good? It depends on what the market
did while you were invested. So RET is not a return — it is your XIRR *minus* the
XIRR of the same money invested in a benchmark fund.

The benchmark is a Nifty 50 **index fund**, taken from the contract's
`BENCHMARK` constant: `BENCH_NIFTY50_HDFC_DG`. I choose the fund rather than the
bare index because you could actually buy it, and because its daily NAV is in
the contract's `nav_history` dataset. The honest limitation: an index fund is
not the index. It charges a fee and has tracking error, so we are comparing you
to a real, slightly imperfect investment rather than to a perfect line on a
chart. That is written into both SCORING.md and ENGINE.md.

The replay is simple. Every rupee you paid into a fund instead buys units of the
benchmark at that day's NAV; every rupee you took out sells those units. At the
end I value the remaining units at the last NAV and use that as the terminal
cash flow. Two details are deliberate and documented:

- I use the most recent NAV on or before the transaction date. If the flow is
  older than the history, I use the earliest available NAV. Interpolating would
  look more precise without adding real information.
- If a redemption exceeds the benchmark units held, the balance goes negative.
  That is a simplification — it means "borrow the benchmark at that NAV". It
  keeps the math well-defined for heavy-redemption portfolios; the alternative
  was to silently skip those flows, which is worse.

One quiet surprise: my synthetic benchmark history sometimes *fell* over the
year despite a positive configured drift, because a random walk with 11%
volatility can do that. That is not a bug — a one-year benchmark can be negative
— but it made the early pressure-test RET column unreadable, so I lowered the
synthetic benchmark volatility to a calmer path. I did not touch the production
math to make a test look nicer; that distinction matters to me.

With the real v1.0 fixture the benchmark NAV history has 76 daily points, which
is enough to replay flows over the available window. The benchmark's TER,
unfortunately, is missing from the curated `ter` dataset — more on that in the
fee devlog.
