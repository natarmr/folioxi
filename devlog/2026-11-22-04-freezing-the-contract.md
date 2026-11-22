# 2026-11-22 — 04: Freezing the contract before two agents collide

## What I set out to do

Two agents are about to start work in parallel. One builds the monthly data pipeline;
the other builds the analysis engine that turns the data into the six card stats. They
cannot talk to each other, so the only thing keeping them compatible is a written data
contract. My job was to freeze that contract, build small real fixtures, and hand each
agent a worktree.

## What I decided

**Portfolio before plans.** A scheme in a CAS has its own ISIN, plus a plan (direct or
regular) and an option (growth or IDCW). The EDA showed that 472 scheme-name groups have
six ISINs each — those variants all share one portfolio. So `fund_master` has one row
per portfolio, and `plan_isins` is a separate lookup ISIN → portfolio. The engine can
collapse a CAS holding to a portfolio with one join. Trying to put both ideas in one
table was the first design I rejected; it made every overlap calculation ask which plan
it was looking at.

**Weights stay in percent.** The EDA scripts normalised everything to fractions (0–1)
because that is convenient for overlap. But the disclosures say `9.28`, not `0.0928`.
I put `weight_pct` in the contract as the literal published number and documented that
the engine divides by 100 when it needs a fraction. Same number, one conversion point,
much less chance of a 100× error.

**Cash is a number, not a row.** Debt, TREPS, T-bills, derivatives and cash have no
stock ISIN and are excluded from `holdings`. If I invented a synthetic "CASH" row, the
overlap metric would treat it as a stock every fund holds. Instead `fund_master` carries
`residual_pct = 100 − Σweight_pct`. PPFAS Flexi Cap, for example, keeps 86.7% of its
NAV in the holdings table; the other ~13% is cash, foreign-bond and derivative residue
that v1 does not model.

**Foreign stocks stay in.** A decision from the project owner: non-INE ISINs are
included and flagged. PPFAS holds US-listed companies, and dropping them would quietly
change what "diversification" means. `is_foreign` and `instrument_type` make the choice
visible to the engine rather than hiding it in a filter.

**TER keeps all four pieces.** The 2026 restructure split the expense ratio into base,
brokerage, transaction cost and statutory levies. I store all four plus the total, and
the docs say the total is the fee-drag input. An earlier version of my thinking kept
only the base ratio; the EDA showed that would hide about half a percentage point.

**A benchmark is a row, not a magic constant.** For RET we need a rate to beat. I chose
HDFC Nifty 50 Index Fund Direct Growth (AMFI code 119063) because it is investable,
has a daily NAV series, and belongs to one of the five AMCs already in scope. It appears
in `fund_master` with `is_benchmark=True` and in `nav_history`, so the engine treats it
like any other series.

**Fixtures from real data.** I did not re-run the EDA. The fixture builder reads the
already-parsed `holdings_all.csv` and join results, then pulls NAV history from AMFI's
API for 15 schemes plus the benchmark. Total: 0.11 MB of Parquet, including the PPFAS
Flexi / HDFC Flexi pair, the HDFC Small Cap control, TER, plan ISINs and aliases. Real
values are fine because this is public disclosure data.

## Dead ends and small surprises

`pydantic` would not accept my first null handling: pandas turns `None` back into `NaN`
when you map a Series, and `pd.NaT` is a `datetime`, so my date check fired before the
null check. The fix was to build row dicts directly with `itertuples` and test `pd.isna`
first. Boring, but it is exactly the kind of thing that would have made one track's
loader accept nulls and the other's reject them.

I also briefly wrote aliases from every low-scoring fuzzy match in the EDA output.
That was wrong: a low score means "probably a different scheme", so those rows would
have silently sent the CAS join to the wrong fund. Aliases now come only from
high-confidence name variants and two manually verified drifts.

## Change rules

Within 1.x, additive only. Anything that removes or reinterprets a column needs a 2.0
bump and an entry in `docs/CONTRACT_CHANGES.md`. Neither track edits contract files;
they propose changes in that changelog and I apply them.

## An awkward discovery

When I went to create the worktrees, two already existed with the branch names I needed.
They held uncommitted parser and engine files, and Track A's branch was built on an
earlier, different contract module. I did not delete any of it. I renamed those branches
to `backup/track-a-precontract` and `backup/track-b-precontract`, moved the
`contract-v1.0` tag to the final commit, and created two clean worktrees from `main`.
The old work is still there if anyone wants it; the new tracks share exactly one
contract.

## What's next

Track A and Track B can start now, each with nothing but this contract and the fixtures
in common.
