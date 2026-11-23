# B-13 — Running the engine on real curated data and real CAS files

Three local CAS PDFs were available: two CDSL demat statements (August and
October 2026) and a CAMS statement. The CDSL files are **holdings-only** and
have no dated cash flows, so RET and DSC stay unavailable for them. The CAMS
file (`CAMS_CAS.pdf`) carries 4 folios, 7 schemes and **21 transactions**, which
unlocks all six stats for that statement. Its password is supplied under a
second `PASSWORD` key in the gitignored `.env`, and the reporter tries every
configured password on every PDF.

The engine had no ingest path for CDSL/NSDL CAS, so `portfolio_from_cdsl_cas`
was added as an additive extension. It joins by AMFI code first (now exposed on
`PlanIsinEntry`), then ISIN, then name, values holdings from the contract's
latest NAV, counts out-of-scope demat equities in warnings, and reports unmapped
funds explicitly. `scripts/analyze_cas_reports.py` writes Markdown reports into
the gitignored `cas_inbox/reports/`, tries every configured CAS password, and
refuses to write any report that trips the PII scanner.

## Effect of the Track A data fixes

Before the fixes, the real curated bundle had 2,761 month-end NAV rows and the
HDFC NIFTY 100 Equal Weight fund failed with a 9,975% weight sum. After the
chunked daily-NAV fetch and the weight-scale fix:

- `nav_history`: 75,364 rows, 522 dates, 151 codes, benchmark 514 rows;
  cadence guard passes (252 trailing-year dates, median gap 1 day).
- `holdings`: 11,755 rows, zero hard failures, HDFC equal-weight fund at
  100 rows / 99.75%.
- RSK on the August statement moved from **1** (160% vol, 7 observations) to
  **46** (20.91% vol, 232 observations). This is the clearest evidence that the
  month-end sampling was silently distorting the score.

## Results on the three statements (as of 2026-10-31)

| Statement | DIV | RET | FEE | CON | DSC | RSK | Overall | Archetype |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| August 2026 (CDSL) | 91 | — | 81 | 78 | 0 | 46 | 58 | The Mixed Bag |
| CAMS (21 transactions) | 99 | 29 | 77 | 68 | 8 | 20 | 48 | The Rollercoaster |
| October 2026 (CDSL) | 99 | — | 77 | 68 | 0 | 20 | 51 | The Rollercoaster |

The CAMS statement's XIRR is **-12.63%** against a benchmark replay of
**-8.25%**, i.e. **-4.38% excess** (RET 29). Only one SIP is tagged in its tape,
so DSC is 8 with regularity set to 0 by design — the report names the missing
explicit SIP flags as the data need. Coverage is 3/7 (43%) for CAMS and 3/11
(27%) for each CDSL statement. The unmapped funds are Bandhan, Motilal Oswal,
Mirae, Tata, gold funds and ETFs: all outside the v1 universe (top 150
equity/index portfolios across five AMCs). Scores therefore describe the
covered slice only; every report states its coverage percentage explicitly.

The real-data E2E regression test (`tests/test_real_data_e2e.py`) passes against
the merged bundle, and `uv run pytest -q` is green on `main` with `DATA_ROOT`
pointing at `data/curated` (112 tests).
