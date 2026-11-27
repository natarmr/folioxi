# Decisions

Running log: decision, why, alternatives rejected. Update in place; newest at bottom.

## 2026-11-22 — Project name: fundface
- **Why:** short, memorable, describes the FIFA-style "player card for funds" concept;
  leaves room for original art.
- **Rejected:** names tied to "gitfut" or "CAS" clones (derivative feel), long names.

## 2026-11-22 — Python 3.11+, uv, src-layout, hatchling, pytest
- **Why:** `uv` is fast and reproducible; Python 3.12 is available locally and satisfies
  `>=3.11`. `src/fundface` with hatchling avoids import-path hacks; pytest with
  `pythonpath=["src"]` is minimal.
- **Rejected:** poetry (uv available via pip), conda, no build backend, notebook-only repo.

## 2026-11-22 — Lock v1 scope as written in SCOPE.md
- **Why:** brief provides an explicit in/out list; treat it as fixed to keep EDA focused.
- **Rejected:** adding debt/hybrid, demat stocks, percentiles, SEO, extension (all out).

## 2026-11-22 — Two data planes: client-only live path, static monthly reference data
- **Why:** "nothing stored" is easiest to guarantee if the CAS never leaves the browser;
  the six stats need shared holdings data, which can be precomputed and shipped static.
- **Rejected:** server upload/parse (violates privacy premise), per-user server queries.

## 2026-11-22 — Raw data gitignored, `data/MANIFEST.csv` committed
- **Why:** raw files may be licensed or contain personal data; a manifest gives
  provenance without committing bytes.
- **Rejected:** committing raw disclosures (licence/storage risk), no manifest.

## 2026-11-22 — Never guess AMC disclosure URLs; scrape the disclosure page
- **Why:** link names vary by month; guessing creates 404s and false "missing month"
  conclusions.
- **Rejected:** hardcoded URL templates.

## 2026-11-22 — Canonical holdings key is ISIN, not instrument name
- **Why:** 34.9% of ISINs have >1 name spelling across AMCs (`Ltd.` vs `Limited`); 12.4%
  of names map to multiple ISINs (mostly debt series). Name joins would both miss and
  mis-merge stocks.
- **Rejected:** name-based key, fuzzy name-only joins.

## 2026-11-22 — Collapse Direct/Regular and Growth/IDCW to one portfolio before joining
- **Why:** 472 NAVAll (AMC, name) groups have exactly 6 scheme ISINs — the different
  plans/options share one underlying portfolio. Joining each plan separately would
  multiply work and break overlap.
- **Rejected:** treating each plan/option as a distinct fund.

## 2026-11-22 — Use Total TER of the held plan (Oct 2026), not base TER
- **Why:** since the 2026 restructure the four components sum exactly to Total TER;
  BER alone omits ~0.5 pp that the investor actually pays. Regular median 2.15% vs
  Direct 1.01% makes plan detection from the CAS necessary.
- **Rejected:** BER-only input, Nov TER (month mismatch with holdings).

## 2026-11-22 — Parser order: Nippon, ICICI, PPFAS, SBI, HDFC
- **Why:** ascending format fragmentation; HDFC needs a per-scheme download loop and a
  browser-style UA.
- **Rejected:** alphabetical order (front-loads the hardest format).

## 2026-11-22 — Fund universe needs AMFI Average AUM (proposed, not fetched)
- **Why:** neither NAVAll nor TER has an AUM column; the top-150 cannot be ranked
  without it. `amfipy` already wraps the AMFI endpoint, so it is the cheapest source.
- **Rejected:** proxying AUM by NAV or by number of holdings (no factual basis).

## 2026-11-22 — Equity filter uses top-level section + ISIN regex
- **Why:** subsection headers such as "(a) Listed..." erase the word "equity" in three
  AMCs; naive state tracking produced 0 equity rows for Nippon and PPFAS. Negative
  derivative subtotals must also be excluded before overlap.
- **Rejected:** row-range hardcoding (breaks monthly), name-only filtering.

## 2026-11-22 — Contract v1.0 locked before parallel tracks
- **Why:** two agents work in parallel and must share one shape for fund, plan, holdings,
  TER, NAV and alias data; any ambiguity becomes two incompatible implementations.
- **Rejected:** letting each track define its own loader, starting both tracks before a
  frozen schema.

## 2026-11-22 — Ranking source: AMFI Average AUM; HDFC bulk fetch approved
- **Why:** user decision recorded verbatim; AUM is required to rank the top 100–150 and
  HDFC's one-file-per-scheme layout is the only way to cover its 92 equity schemes.
- **Rejected:** NAV/AUM proxies, limiting the universe to the 5 HDFC files already held.
- **Deferred:** NSDL/CDSL code mapping (v1 is CAMS/KFintech CAS only).

## 2026-11-22 — Foreign holdings included and flagged; overlap = Σmin(weight)
- **Why:** user decision. Non-INE ISINs stay in `holdings` with `is_foreign=True` and
  `instrument_type='foreign'`. Overlap is the smoke-test metric, computed on `weight_pct`.
- **Rejected:** dropping foreign stocks, Jaccard-style overlap.

## 2026-11-22 — Fee drag uses Total TER of the held plan
- **Why:** user decision, consistent with EDA (components sum exactly to total; regular
  median 2.15% vs direct 1.01%). BER alone understates cost.
- **Rejected:** base TER, a single blended rate.

## 2026-11-22 — Benchmark: HDFC Nifty 50 Index Fund Direct Growth (AMFI 119063)
- **Why:** concrete, in one of the five target AMCs, direct/growth so it represents the
  lowest-cost passive reference for RET (XIRR on identical cash flows).
- **Rejected:** the Nifty 50 TRI index itself (not investable, no NAV series in NAVAll),
  an index fund from an AMC outside the existing data set.

## 2026-11-22 — Weights stored as `weight_pct` (0–100), residual in `fund_master`
- **Why:** disclosures publish %-to-NAV; storing that number directly avoids a unit
  conversion error at the source. Cash/debt/derivatives are excluded from `holdings`, so
  `residual_pct = 100 - Σweight_pct` keeps the weights interpretable.
- **Rejected:** storing fractions (EDA internal unit) in the shared contract, inventing a
  synthetic "cash" stock row.

## 2026-11-22 — Contract access layer uses pydantic + Parquet, not pandera
- **Why:** row-level models give exact nullability/enum checks with a tiny dependency;
  pyarrow handles Parquet. Fixtures are the default `DATA_ROOT`.
- **Rejected:** pandera (heavier, version-sensitive), each track writing its own reader.

## 2026-11-22 — Preserved pre-existing track work before creating clean worktrees
- **Context:** two worktrees already existed with the requested branch names, uncommitted
  parser/engine work, and a different, earlier contract implementation.
- **Decision:** renamed their branches to `backup/track-a-precontract` and
  `backup/track-b-precontract` (all files preserved), force-moved `contract-v1.0` to the
  final contract commit, then created `../gitcas-track-a` and `../gitcas-track-b` from
  clean `main`.
- **Why:** deleting or overwriting unfamiliar uncommitted work is unsafe; the parallel
  tracks must start from the frozen contract, not from a different one.
- **Rejected:** removing the old worktrees, force-moving the branches onto main, running
  the tracks against two different contracts.

## 2026-11-25 — CAS-first universe expansion, with NAV-only ETF/gold rows
- **Why:** the real CAS statements hold funds outside the five-AMC top-150. A
  public watchlist of their ISINs fixes join coverage immediately without
  rebuilding the ranking or writing 20 parsers at once. Gold/ETF products have
  no equity disclosure, so they are included as `is_equity=False` NAV-only rows
  that still contribute value, fees and NAV-based risk.
- **Rejected:** replacing the 150-fund universe with a global top-150 (would
  drop currently covered funds), inventing synthetic holdings for gold/ETFs,
  and treating CAS ISINs as secret data (they are public scheme identifiers).

## 2026-11-22 — Engine reads data only through the shared contract adapter
- **Why:** CONTRACT.md v1.0 and `fundface.contract` are the single source of truth;
  the engine maps their rows/units to its own small `ReferenceData` protocol in one
  file (`engine/contract_adapter.py`). Contract weights/TER are percent and are
  divided by 100 in that adapter only.
- **Rejected:** reading Parquet files in the engine, duplicating loaders, guessing units.

## 2026-11-22 — Unmapped schemes are reported, never silently dropped
- **Why:** a joined-away scheme would silently corrupt overlap, concentration and fees;
  the Result has an explicit `unmapped_schemes` list and a warning count.
- **Rejected:** skipping unmapped schemes without a trace, faking a mapping by fuzzy name.

## 2026-11-22 — Repeated holdings of the same scheme are merged before overlap
- **Why:** two CAS folios of one scheme are one fund economically; leaving them separate
  made every stock look "duplicated" and collapsed DIV to ~20 for a single fund.
- **Rejected:** treating each folio as a distinct fund (false overlap signal).

## 2026-11-22 — XIRR uses grid bracketing + bisection; Newton is only a cross-check
- **Why:** bisection cannot diverge near r=-1 and handles all-negative/short/zero-value
  flows without a guess; the independent Newton solver agrees to 1e-6 on random sets.
- **Rejected:** Newton as the production solver, returning a rate when no sign change exists.

## 2026-11-22 — RSK is current-basket constant-weight volatility, not historical account risk
- **Why:** account-level unit history (past SIPs/switches/redemptions) is not in the
  reference bundle. We say so and name the data addition instead of inventing a proxy.
- **Rejected:** using fund-category volatility as a stand-in, silently ignoring the gap.

## 2026-11-22 — Scoring slopes: RET 490, FEE 4000 on absolute TER
- **Why:** returns are noisy (±10pp ≈ ±49 points), fees are certain and compound
  (1pp above a 0.5% anchor ≈ 40 points). Score FEE from absolute value-weighted TER
  so it works with the frozen v1.0 contract, which has no benchmark TER row.
- **Rejected:** making FEE depend on a missing row, inventing a benchmark TER,
  using base TER.

## 2026-11-23 — Closed the fee gap after Track A finished
- **Context:** Track A's final curated `ter` dataset still has no benchmark row; they
  treat the benchmark as a NAV-only reference. Rather than edit a frozen contract
  dataset, the engine scores FEE from absolute TER and keeps the benchmark comparison
  as optional analytics when a provider supplies it.
- **Why:** a card stat must be computable from the shipped contract without fabricating
  data. The rupee cost and 10/20-year projections are unchanged.
- **Rejected:** adding a guessed benchmark TER row to the contract fixture, leaving FEE
  blank on real portfolios.
- **Also:** merged Track A's final branch, split the two `test_e2e.py` files into
  engine/pipeline versions, and added a tested optional `POST /analyze` endpoint.

## 2026-11-22 — Zero-value portfolios get blank stats and "No Open Holdings"
- **Why:** a fully redeemed portfolio has nothing to describe for DIV/CON/FEE/RSK; scoring
  it from leftover realised return produced a misleading gold rating.
- **Rejected:** assigning arbitrary neutral values, keeping the old gold rating.

## 2026-11-22 — Optional FastAPI endpoint accepts no CAS file
- **Why:** a CAS must never reach a server (v1 scope). The endpoint takes an already-reduced
  PII-checked Portfolio, rechecks output, and keeps nothing after the response. FastAPI is
  an optional extra because this run has no frontend.
- **Rejected:** accepting PDF uploads server-side, adding FastAPI as a hard dependency.

## 2026-11-22 — Track A ported onto the frozen v1 contract (no contract edits)
- **Context:** my first pass used a self-authored interim contract before the shared
  `src/fundface/contract/` package existed. That work is preserved on
  `backup/track-a-precontract`; the live pipeline now writes Parquet datasets that
  pass the shared `validate_dataset` with no changes to contract files.
- **Why:** Track B consumes the frozen contract; a second schema would silently break
  the engine.
- **Rejected:** editing `docs/CONTRACT.md` to fit my interim columns; shipping the
  old CSV datasets.

## 2026-11-22 — Universe = top 150 by AMFI AAUM within the five target AMCs
- **Why:** the global top-150 portfolio ranking spans ~25 AMCs; only 20–31% sits in
  the five AMCs whose disclosures Track A fetches, which makes a 90% parse target
  impossible. The five AMCs hold 215 equity/index portfolios (841 NAVAll rows),
  enough for 150. Index funds are included: NAVAll files them under "Other Scheme -
  Index Funds", not "Equity Scheme".
- **Rejected:** reporting ~25% coverage against a 25-AMC universe. The global
  ranking is recorded as a known gap in `PIPELINE_STATUS.md`.
- **Note:** AMFI AAUM is reported in ₹ lakh; the pipeline divides by 100 for the
  contract's `aum_cr` (₹ crore).

## 2026-11-22 — Parser order by universe coverage: ICICI, HDFC, SBI, NIPPON, PPFAS
- **Why:** the selected universe holds 47/38/35/27/3 schemes in those AMCs. The
  earlier EDA order was by format complexity, not coverage.

## 2026-11-22 — HDFC bulk fetch uses discovered links, never URL templates
- **Why:** the disclosure page embeds its file list as JSON; 112 October files were
  scraped and downloaded with a 1.2 s per-host gap, hash/ETag caching and
  retry/backoff. Blocked hosts are reported as manual steps, not circumvented.

## 2026-11-22 — Parser frames are a contract superset
- **Why:** parsers cannot know a portfolio `scheme_id` before alias resolution, so
  their frames carry both the official `holdings` columns and audit fields
  (`scheme_key`, `source_file`, ...). Contract v1 allows additive columns; the
  curated Parquet dataset contains exactly the official columns.

## 2026-11-22 — Duplicate stock ISINs are aggregated, not dropped
- **Why:** the contract key is `(month, scheme_id, stock_isin)`. A repeated ISIN in
  one disclosure is summed into one `weight_pct` and the count is recorded in the
  quality report, so no weight silently disappears.

## 2026-11-22 — Hard checks replace a bad month with the previous good month
- **Why:** weight sum, ISIN format, positive weight and contract validation are hard;
  row drift and missing TER/NAV are warnings with an explained exception.

## 2026-11-22 — Scheduling prepared; datacenter blocking untested
- **Why:** no GitHub remote exists here, so a hosted-runner probe cannot be run. The
  workflow records HTTP status from every run; fallback is a self-hosted runner or
  local schedule. No evasion is attempted.

## 2026-11-26 — v2 is a website: PDF in, card + report out, nothing stored
- **Why:** the product cannot ask people to clone a repo or install Python. The
  whole path (CAS parse → engine → card → report) must run in the browser.
- **Rejected:** any installed companion or local Python backend behind the site;
  that makes v2 a failure, not a fallback.
- **Gate:** browser output must match the Python oracle field-for-field on a real
  CAMS and a real CDSL/NSDL statement before any UI work is built on it.

## 2026-11-26 — No accounts, no auth, no persistence in v2
- **Why:** user decision; "take PDF, make card + report" is the entire goal.
  Hosting accounts or storing user data would break the founding privacy premise.
- **Rejected:** cloud accounts, login, saved-card history, `localStorage` /
  `sessionStorage` / IndexedDB / cookies, service-worker data caches, telemetry.
  A user-triggered PNG/report download is an output, not app state.

## 2026-11-26 — v2 coverage uses additive 1.x changes, not contract 2.0
- **Why:** `fund_master.amc` is an unconstrained `str`, so new AMCs are new rows;
  `holdings.instrument_type` is a `Literal`, so debt/demat go into **new**
  datasets rather than being pushed into `holdings`. No unit, key or nullability
  change is needed.
- **Rejected:** 2.0, renaming/reinterpreting columns, adding debt rows to
  `holdings`, synthetic holdings for NAV-only products.
- **Process:** proposals live in `docs/V2_CONTRACT_PROPOSALS.md`; the contract
  owner applies accepted entries. No frozen file was edited to write them.
