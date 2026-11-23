# A-06 — TER and NAV are their own little puzzles

The AMFI TER file for October 2026 has 15 columns after the 2026 restructure: base
expense ratio, brokerage, transaction cost and statutory levies, separately for
Regular and Direct. The EDA verified that the four parts sum exactly to Total TER,
so I use **Total TER** in the `ter` dataset. The file has one row per day per scheme;
I keep the last row per scheme code.

The join is the weak point. TER is keyed by an NSDL code such as
`360O/O/H/BHF/23/07/0007`, while NAVAll uses a numeric AMFI code. NSDL mapping was
deferred by decision, so I map by scheme name inside the universe and record the
match rate in the manifest. Anything unmatched stays a warning with an explained
exception in `quality_report.csv` — I do not fabricate a fee for a fund I cannot
identify.

NAV history comes from AMFI's `nav-history` endpoint, keyed by the same numeric
scheme code NAVAll uses. I fetch the primary plan of each of the 150 portfolios for
a three-year window ending at the holdings month, cache each response under
`data/interim/nav_history/<code>.json` and skip already-cached codes on a rerun. The
only thing I discovered late is that one history response can contain several plan
variants; I keep the first group (the plan whose code I asked for) to avoid two
NAVs on the same `(scheme_id, date)` key.

NAVAll itself gets the EDA filter rules: keep the latest NAV date per scheme, drop
zero/negative NAVs, drop names containing "segregat" or "illiquid", and require an
`INF` growth ISIN. In this run 14,481 rows became 3,832 equity/index rows, then
3,826 after stale/zero filtering.

**Update (month-end sampling, later replaced):** the per-scheme history endpoint
timed out on a three-year range, so I first switched to AMFI's all-NAV-by-date
endpoint and sampled 25 month ends. That was a mistake: it broke the contract's
"daily NAV" promise, forced every SIP date in the benchmark replay to be
approximated, and left RSK with only ~7 observations after annualising by √252.

**Fix:** the endpoint did not have a hard 90-day limit here — a 90-day request
returns in ~5 s and a 365-day request in ~10 s. `fetch_nav_history` now splits
the three-year window into bounded chunks (365 days by default, configurable),
caches each response under `data/interim/nav_history/<code>_<from>_<to>.json`,
selects the plan group matching the requested code, and dedupes on
`(date, amfi_code)`. A hard validation check now rejects any month with fewer
than 200 distinct NAV dates or a median gap above 7 days in the trailing year,
so this downgrade cannot silently return. The daily SQLite release at
`captn3m0/historical-mf-data` was considered as a fallback but its dump is ~382 MB
compressed, so chunked AMFI calls were the cheaper source.
