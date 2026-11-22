# A-11 — I built against the wrong contract, and had to port

Halfway through, the worktree layout changed under me. The repository gained a
`main`, a `track-a/pipeline` and a `track-b/engine` worktree, and my branch was
renamed to `backup/track-a-precontract`. The reason was important: a contract owner
had frozen a shared `docs/CONTRACT.md` and a `src/fundface/contract/` package with
pydantic row schemas and Parquet storage. Track B was already building the analysis
engine against it. My own interim contract — CSV files, fraction weights, different
column names — was incompatible.

I did not edit the shared contract. That would have broken Track B silently. I
created a new branch from `main`, kept the five parsers and their fixtures (they
were the valuable, reusable part), and rewired everything else:

- parsers now emit a superset that includes the official `holdings` columns
  (`stock_isin`, `weight_pct`, `instrument_type`, ...) plus the audit fields the
  pipeline needs before alias resolution;
- curated output is Parquet, validated by the shared `validate_dataset`;
- `weight_pct` is percent, not a fraction, and the cash/debt residual lives in
  `fund_master.residual_pct`;
- the benchmark is the contract's `BENCH_NIFTY50_HDFC_DG` (AMFI code 119063).

The old work is preserved on the backup branch, not deleted. This cost me a rewrite
of the join and validation layers, but it is exactly why the contract was frozen
before the two tracks ran in parallel. The lesson: check for a shared interface
*first*, even when the brief says the file already exists and your worktree does
not show it.
