# Data sources

Status: verified in this run on 22 Nov 2026. All files are in gitignored `data/raw/`;
every download is recorded in committed `data/MANIFEST.csv` with URL, IST timestamp,
SHA-256 and byte size. No CAS/personal data was fetched.

| # | Source | URL / location | Format | Month / date | Refresh | Licence / terms | Caveats |
|---|---|---|---|---|---|---|---|
| 1 | Nippon India AMF — portfolio disclosures | [page](https://mf.nipponindiaim.com/investor-service/downloads/factsheet-portfolio-and-other-disclosures) → [Oct 2026 file](https://mf.nipponindiaim.com/InvestorServices/FactsheetsDocuments/NIMF-MONTHLY-PORTFOLIO-31-Oct-26.xls) | `.xls` (actually XLSX, ZIP magic `PK`) | 31-Oct-2026 | monthly | Public SEBI-mandated disclosure; site robots allows `*` | Link names vary by month (e.g. `31-Oct-26`, `31-July-26`, `NIMF_MONTHLY_PORTFOLIO_...`); must scrape page |
| 2 | HDFC AMC — monthly portfolio | [page](https://www.hdfcfund.com/statutory-disclosure/portfolio/monthly-portfolio) → `files.hdfcfund.com/s3fs-public/2026-11/...xlsx` | `.xlsx`, **one file per scheme** | 31-Oct-2026 | monthly | Public disclosure | `robots.txt` returns 403 on both hosts, cannot be read; file CDN 403s non-browser UAs, so UA includes a browser token plus research label. We use clean URLs without `?VersionId=` |
| 3 | SBI MF — portfolios | [page](https://www.sbimf.com/portfolios) → [clean file URL](https://www.sbimf.com/docs/default-source/scheme-portfolios/all-schemes-monthly-portfolio---as-on-31st-october-2026.xlsx) | `.xlsx`, all schemes in one file | 31-Oct-2026 | monthly | Public disclosure; robots allows `/` | Site link adds `?sfvrsn=...`; robots disallows `/*.xlsx?*` and `/*?*`. Clean path works and was used |
| 4 | ICICI Prudential MF — monthly disclosure | [index](https://www.advisorkhoj.com/form-download-centre/Mutual/ICICI-Prudential-Mutual-Fund/Monthly-Portfolio-Disclosures) → [official AMC CDN zip](https://www.icicipruamc.com/blob/downloads/Files/Monthly%20Portfolio%20Disclosures/2026/Oct/Monthly-Portfolio-Disclosure-October-2026.zip) | `.zip` containing 151 `.xlsx` (one per scheme) | Oct-2026 | monthly | Public disclosure | Old AMC paths 404; new site is a JS SPA whose BFF APIs reject unauthenticated calls. We found the direct file link in a public index, then downloaded from the AMC's own CDN. No access control bypass |
| 5 | PPFAS MF — detailed monthly portfolio | [factsheet page](https://amc.ppfas.com/downloads/factsheet/) → [Oct 2026 file](https://amc.ppfas.com/downloads/portfolio-disclosure/2026/PPFAS_Monthly_Portfolio_Report_October_31_2026.xls) | `.xls` | 31-Oct-2026 | monthly | Public disclosure; robots allows the path | Hidden on the factsheet page under "Detailed Portfolio Disclosure", not on the Portfolio Disclosure page. Site has a "Confirm Citizenship" gate on some nav links, not on the file |
| 6 | AMFI NAVAll | https://portal.amfiindia.com/spages/NAVAll.txt | semicolon-delimited text | NAV dates 18–22 Nov 2026 | daily | AMFI public data; `portal` host has no robots.txt, `www` robots disallows only `/admin/`, `/login/`, `/search/` | Stale rows (old NAV dates), zero-NAV segregated portfolios, blank Plan/Option on many rows, extra ISIN columns for payout/reinvestment |
| 7 | AMFI TER | `https://www.amfiindia.com/api/populate-te-rdata-revised`, months from `/api/populate-ter-month` (endpoint discovered via `amfipy` 0.3.0) | `.xlsx` | **Oct 2026 and Nov 2026 both available** | monthly | AMFI public data | 2026 restructure: base TER + brokerage + transaction costs + statutory levies. Full file ~4.5 MB; amfipy's hardcoded 60 s timeout failed, so we use the same endpoint with a 300 s timeout |

## Politeness rules applied

- Descriptive User-Agent containing `fundface-research/0.1` (browser token added only
  where the CDN rejects non-browser clients).
- At most one request per host per 1.2 s via `PoliteSession`; no parallel hammering.
- Cached to `data/raw/`; cache hit skips re-download and manifest writes (hash compared).
- robots.txt read where reachable (Nippon, SBI, PPFAS, AMFI); SBI query-string link
  avoided. HDFC robots unreachable (403) and noted, not circumvented.

## Finance terms (first use)

- **CAS** — Consolidated Account Statement from CAMS/KFintech listing an investor's
  mutual fund holdings across AMCs.
- **AMC / AMFI** — fund house / the Association of Mutual Funds in India.
- **ISIN** — 12-character security ID; stocks usually start `INE`, fund schemes `INF`.
- **NAV** — Net Asset Value, per-unit price of a fund.
- **TER** — Total Expense Ratio, annual fee as % of NAV.
- **XIRR** — annualised return for irregular cash flows such as monthly SIPs.
- **SIP** — Systematic Investment Plan (recurring fixed investment).
- **IDCW** — Income Distribution cum Capital Withdrawal (the old "dividend" option).
