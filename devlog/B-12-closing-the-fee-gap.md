# B-12 — Closing the fee gap once Track A was finished

For most of this run, FEE was the awkward one. The user's decision said fee drag
should use the Total TER of the plan the investor holds, and I had built the
analytics exactly that way: value-weighted TER, rupees per year, and a 0%-return
projection. But I had also made the *stat* depend on subtracting the benchmark
fund's TER — and Track A's frozen v1.0 `ter` dataset has 30 rows for 15 schemes
and no benchmark row at all. So on any real portfolio FEE came back as `null`.

I had deliberately not patched that by inventing a number. When Track A finished
I went back to look rather than assume they had fixed it. They hadn't — and their
devlog explains why: the benchmark is a NAV reference, not a disclosure-backed
portfolio, so it is exempt from holdings checks and has no TER row. That is a
perfectly reasonable scope decision. It also meant the gap was mine to close.

The fix was to stop making a card stat depend on data the contract does not
ship. FEE is now scored from the **absolute** value-weighted TER: 0.5% maps to
99, 3.0% maps to 1, linear in between, so each extra percentage point costs 40
points. That is closer to the original decision ("use the held plan's Total TER")
than the relative formulation was. A cheap Direct plan at 0.69% scores 91; two
Regular plans at about 2.15% score 33 and get "The Fee Payer". The benchmark
comparison is still computed and reported in `analytics.fees` whenever a
provider supplies it — the synthetic test provider does, so the excess-cost
arithmetic stays covered — but it is no longer a precondition for the stat.

I re-ran the 12 synthetic portfolios. The diversified one moved from FEE 77 to
66, the high-fee one from 52 to 33, and the archetypes stayed sensible. I also
added a note in the Result warnings saying plainly that the benchmark TER is
absent, so nobody mistakes `null` excess cost for a zero cost.

Two other things I finished while I was in there. I merged Track A's final
branch and resolved the collisions: both tracks had written a `tests/test_e2e.py`,
so I split them into `test_e2e_engine.py` and `test_e2e_pipeline.py` rather than
dropping either. And I turned the optional FastAPI endpoint from a one-off smoke
test into a real test file that skips cleanly when the `api` extra is not
installed, and passes with `uv run --extra api python -m pytest -q`.

Nothing in the contract was edited. That mattered more than the formula: a
frozen schema is the thing keeping two tracks from silently drifting apart.
