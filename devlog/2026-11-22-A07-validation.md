# A-07 — The part that earns trust

Validation is where I spent the most thought, because a pipeline that quietly
writes bad data is worse than one that stops. Every check has a recorded level in
`validation.py` and is copied into `quality_report.json` so a reviewer can see which
rule fired.

Hard checks: equity-like weight sum in **85–105 percent of NAV** (the residual is
cash, debt and derivatives), 12-character stock ISIN pattern, positive weight,
duplicate `(scheme, ISIN)` *unless aggregated*, and the frozen contract's
`validate_dataset`. Warning checks: row-count drift beyond ±30% versus last month,
and missing holdings/TER/NAV with an explained exception. The benchmark is a NAV
series, not a disclosure-backed portfolio, so it is exempt from the holdings check
but its NAV series is a hard requirement.

The bad-month rule is simple: if a scheme fails a hard check, I take its previous
month's rows from `data/curated/<prev>/holdings.parquet` instead. The failing rows
never reach the output. The quality report lists the scheme, the failed check and
the replacement. A bad month cannot replace a good one.

I wrote deliberately corrupted inputs for the tests. Some are shared-contract
failures — a zero or 101% weight, a non-numeric weight, an unknown `instrument_type`,
a missing column, a duplicate primary key. Others are Track A hard checks the shared
row validator does not own: a malformed ISIN string is a legal `str` to pydantic, so
`check_scheme` catches it. That split took me a while to accept: the contract checks
*shape*, my pipeline checks *meaning*. One test also caught a fixture summing to 85
percent, below my own floor; I fixed the fixture rather than the gate.
