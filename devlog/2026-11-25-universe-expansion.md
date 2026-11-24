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

Next step is a parser for whichever real disclosure files are supplied, using
`base.py` helpers and synthetic-fixture tests, then a second re-curation and
report regeneration.
