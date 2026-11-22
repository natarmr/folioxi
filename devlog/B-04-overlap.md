# B-04 — Overlap: what "owning the same stock" actually means

The project already had a definition before I started: pairwise overlap is the
sum, over stocks held by both funds, of the *smaller* of the two weights. I kept
it exactly. For two funds that both hold 4% of HDFC Bank, that stock contributes
0.04; for one holding 4% and the other 7%, it contributes 0.04. It answers "how
much of the two portfolios is the same companies?" and it has a nice property:
if one fund is fully inside the other, the answer is the smaller fund's equity
weight.

The EDA report gave me a real anchor to check against: Parag Parikh Flexi Cap vs
HDFC Flexi Cap shared 20 stocks and scored 0.3036, while HDFC Flexi vs HDFC Small
Cap scored 0.0297. My synthetic pair of near-identical large-cap funds scores
0.95 (the contract equity weights sum to 0.95, so that is effectively full
containment). Disjoint funds score 0. The property tests check symmetry and the
0–1 bound — although I had to fix my *test* first, because I had generated
weights that summed to 5. Overlap is bounded by the sum of weights, so the test
was wrong, not the function.

The portfolio-level number took more thought. I weight each fund's holdings by
the investor's value in that fund, add up exposure per stock ISIN, and then ask:
what share of that aggregate stock money sits in companies held by two or more
funds? That is `duplicated_share`. The top duplicated stocks are just the
largest entries, with a fund count so you can see *why* they are duplicated.

My first synthetic "good diversified" portfolio scored DIV 21. I was ready to
blame the formula, but the data was at fault: I had accidentally given two of
the four funds identical holdings. Once I gave them distinct stock subsets, the
same portfolio scored 70. This is exactly why I put the pressure test in the
repo — it forces you to look at the numbers instead of arguing about them.

Foreign holdings are included everywhere, per the project decision. The
aggregate-exposure helper is shared with concentration and RSK, so the three
stats cannot drift apart.
