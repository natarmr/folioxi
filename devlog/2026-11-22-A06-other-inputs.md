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

**Update (after the timeout dead end):** the per-scheme history endpoint took 45-60 s or timed out on a multi-year range. I switched to AMFI's all-NAV-by-date endpoint, which returns every scheme's NAV for one date in about 7 s. Sampling 25 month ends covers all 151 primary codes with 25 requests. The curated 
av_history is therefore month-end, not daily - a documented limitation, not a silent downgrade.
