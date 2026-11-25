# 25 Nov 2026 — Universe expansion, Phase 1

## Phase 1: CAS-driven watchlist (done)

The real CAS statements hold funds outside the five-AMC top-150. Contract
change 1.0.2 force-includes eight public scheme ISINs from the CAS reports:

- `INF194KB1AL4` Bandhan Small Cap (equity, needs parser)
- `INF247L01999` Motilal Oswal Large & Midcap (equity, needs parser)
- `INF247L01CW5` Motilal Oswal Nifty India Defence Index (equity, needs parser)
- `INF769K01HP3` Mirae Asset S&P 500 Top 50 ETF (NAV-only)
- `INF179KC1965` HDFC Nifty 50 ETF (NAV-only)
- `INF732E01045` Nippon India ETF Nifty Next 50 (NAV-only)
- `INF277KA1976` Tata Gold ETF (NAV-only)
- `INF200K01RP8` SBI Gold Fund (NAV-only)

`build_universe()` now returns 158 candidates instead of 150. The five
ETF/gold rows are `is_equity=False` and are exempt from the holdings-coverage
warning; they still get NAV, TER (where published) and valuation. Tests in
`tests/test_watchlist.py` cover both behaviours. A true global top-150 across
~25 AMCs remains deferred.

## Phase 2: disclosure parsers (blocked on sources)

I will not guess monthly file URLs — names vary by month and a guess looks like
a false "missing month". What I found:

- **Bandhan**: the portfolio page is JS-rendered. Using the in-app browser I
  selected *Monthly and Half Yearly → 2026 → October → Bandhan Small Cap Fund*
  and captured the download request:
  `GET https://bandhanmutual.com/investor/v1/dashboard/download-doc?filepath=<encoded GCS xlsx URL>&fname=...`.
  The GCS URL contains monthly UUIDs and comes from an obfuscated client-side
  API, so a headless scraper needs either that list endpoint or the XLSX files
  placed locally (the existing `manual_steps.txt` pattern).
- **Motilal Oswal**: the aggregator page lists an October 2026 XLSX, but that
  link returns **404**; the official AMC page has factsheet PDFs only, no
  month-end portfolio link. AMFI's central disclosure page just redirects to
  AMC sites — there is no common file API.

## Phase 2: parsers (done for the two equity funds)

The user supplied `data/raw/BANDHAN_small_cap_2026-10.xlsx` (267 equity rows,
91.28% weight sum). A subagent found the live Motilal Oswal October file on the
official AMC page by inspecting the rendered DOM:

```
https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/month-end-portfolio/2026/nov/Scheme%20Portfolio%20Details%20October%202026.xlsx
```

It is a 93-sheet workbook (`Index` + 92 scheme sheets) covering both
`YO20` Large and Midcap Fund (98.2% equity) and `YO52` Nifty India Defence
Index Fund (100.06%). `parsers/bandhan.py` and `parsers/motilal.py` follow the
shared `base.py` helpers, keep only the equity sections, and have synthetic
fixture tests plus real-file smoke tests. `WATCHLIST_HOLDINGS_AMCS` now brings
these two AMCs into disclosure discovery; cached raw files are reused, so a
rerun does not re-download.

The remaining five watchlist funds are NAV-only and need no disclosure file.

## Result

Final curation: 158 candidate portfolios + benchmark, 78 disclosure files parsed,
12,178 holdings rows, 79,475 daily NAV rows, **0 hard failures / 5 warnings**.
153 of 158 portfolios have holdings; the five without are two unmapped core
disclosures and three genuinely NAV-only gold/ETF funds.

CAS reports regenerated with 100% fund-join coverage:

| Statement | DIV | RET | FEE | CON | DSC | RSK | Overall | Tier |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| August CDSL | 75 | — | 98 | 85 | 0 | 70 | 66 | gold |
| CAMS (21 transactions) | 90 | 99 | 97 | 84 | 8 | 48 | 71 | gold |
| October CDSL | 82 | — | 98 | 86 | 0 | 69 | 67 | gold |

The big moves are from funds that used to be excluded: e.g. CAMS FEE 77 → 97
and DIV 99 → 90 as value-weighted TER and overlap now include the new schemes.
RET 99 is the clamp on a +10.8 pp excess over a benchmark replay that fell
-21% on this small transaction tape; it is sensitive to the 21 dated flows, not
a market forecast. RSK remains current-basket volatility from 232 daily points.

## P0 follow-up (26 Nov)

- Missing disclosures now produce an exact manual step for **every** AMC, so a
  future month cannot silently omit a fund. Tested for Bandhan and ICICI.
- TER joining now consults the committed alias table. This cleared the two
  `coverage_ter` warnings (SBI Yield Fund vs "SBI Dividend Yield Fund", ICICI
  Prudential Yield Fund vs "Dividend Yield Fund").
- A full alias was added for HDFC's Dividend Yield Fund disclosure file, which
  cleared its holdings warning. The only remaining warning is Nippon India MNC
  Fund, whose disclosure sheet is genuinely absent from Nippon's workbook.
- Final 2026-10 curation: 12,304 holdings rows, 318 TER rows, **0 hard
  failures / 1 warning**.
- A 2026-09 smoke month was curated with only the two manually supplied
  disclosures (316 holdings rows, 153 warnings). It is not a usable second
  month; the bad-month fallback remains proven by `test_bad_month_keeps_previous_data`.
  Completing it manually would require September files for ICICI, SBI, HDFC,
  Nippon and PPFAS — deliberately not pursued for a small personal project.
