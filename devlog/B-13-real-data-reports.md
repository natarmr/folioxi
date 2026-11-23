# B-13 — Running the engine on real curated data and real CAS files

Three local CAS PDFs were available: two CDSL demat statements (August and
October 2026) and, briefly, one CAMS statement. All three are **holdings /
valuation summaries**: the CAMS file had `transactions: []` and the CDSL files
have only balances and NAVs. RET and DSC are therefore honestly unavailable —
they need dated cash flows. A CAMS/KFintech **transaction** statement is the
smallest data addition that would unlock all six stats.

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

## Results on the two remaining CDSL statements (as of 2026-10-31)

| Statement | DIV | RET | FEE | CON | DSC | RSK | Overall | Archetype |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| August 2026 | 91 | — | 81 | 78 | 0 | 46 | 58 | The Mixed Bag |
| October 2026 | 99 | — | 77 | 68 | 0 | 20 | 51 | The Rollercoaster |

Only **3 of 11** mutual funds in each statement map to the v1 universe (top 150
equity/index portfolios across five AMCs). The unmapped funds are Bandhan,
Motilal Oswal, Mirae, Tata, gold funds and ETFs. Scores therefore describe the
covered slice only; the reports state the coverage percentage explicitly.

The real-data E2E regression test (`tests/test_real_data_e2e.py`) passes against
the merged bundle, and `uv run pytest -q` is green on `main` with `DATA_ROOT`
pointing at `data/curated` (112 tests).
