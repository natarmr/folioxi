# Data sources

Status: skeleton written in Phase 0; URLs, months, columns and caveats are filled in
after the actual fetches in Phase 1. "Verified" means observed in this run.

| # | Source | URL / location | Format | Refresh | Licence / terms | Caveats |
|---|---|---|---|---|---|---|
| 1 | Nippon India equity portfolio disclosures | disclosure page (links scraped, not guessed) | monthly `.xls` | monthly | Public disclosure; treat as factual data, attribute AMC | Link names vary by month |
| 2 | HDFC AMC equity portfolio disclosures | AMC disclosure page | monthly `.xls`/`.xlsx` | monthly | Public disclosure | — |
| 3 | SBI AMC equity portfolio disclosures | AMC disclosure page | monthly | monthly | Public disclosure | — |
| 4 | ICICI Prudential equity portfolio disclosures | AMC disclosure page | monthly | monthly | Public disclosure | — |
| 5 | PPFAS (Parag Parikh) equity portfolio disclosures | AMC disclosure page | monthly | monthly | Public disclosure | — |
| 6 | AMFI NAVAll | https://portal.amfiindia.com/spages/NAVAll.txt | daily text | daily | AMFI public data | Stale rows, zero-NAV segregated portfolios, plan/option columns |
| 7 | AMFI TER | AMFI TER page and/or `amfipy` (`client.ter.download_excel`) | monthly Excel | monthly | AMFI public data | TER restructured in 2026 (base + brokerage + transaction + statutory) |

## Politeness rules (applied to all sources)

- Identify every request with a descriptive User-Agent containing a contact label.
- Rate-limit to at most one request per host per ~1–2 s; no parallel hammering.
- Cache to `data/raw/`; skip re-download of unchanged files (compare hash/size).
- Respect `robots.txt` and terms; no scraping behind logins or access controls; no
  circumvention of blocks. If blocked, request a manual download instead.

## Finance terms (first use)

- **CAS** — Consolidated Account Statement, the statement CAMS/KFintech emails that
  lists all your mutual fund holdings across AMCs.
- **AMC** — Asset Management Company; the fund house (e.g. HDFC, PPFAS).
- **AMFI** — Association of Mutual Funds in India; the industry body publishing NAV and
  TER data.
- **ISIN** — International Securities Identification Number, a 12-character unique ID.
  Stocks held usually start `INE`; mutual fund schemes themselves start `INF`.
- **NAV** — Net Asset Value, the per-unit price of a fund.
- **TER** — Total Expense Ratio, the annual fee a fund charges, expressed as % of NAV.
- **XIRR** — annualised return for irregular cash flows (e.g. monthly SIPs).
- **SIP** — Systematic Investment Plan; a recurring fixed investment.

_Filled in during Phase 1._
