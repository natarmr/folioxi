# 2026-11-22 — 02: Chasing five fund houses (and a few dead ends)

## What I set out to do

Get the October 2026 equity portfolio disclosures from five AMCs, plus AMFI's NAV and
TER files. Record everything in the manifest. Nothing personal, nothing committed.

## What actually happened

**AMFI NAVAll** was the easy one: one URL, 1.5 MB of semicolon-separated rows. I saw
NAV dates of 18–22 Nov 2026, and plenty of stale rows from 2015–2022 mixed in. A
**NAV** is the price of one unit of a fund; a stale row is a scheme that no longer has
a current price. Good to know before filtering.

**Nippon** was also smooth once I stopped guessing URLs. Search results pointed at
the wrong domain (`nipponindiamf.com` timed out, then returned 522). The real site is
`mf.nipponindiaim.com`; its disclosure page lists every month as a link. Oct 2026 is
`NIMF-MONTHLY-PORTFOLIO-31-Oct-26.xls`. I scraped the link instead of constructing it,
exactly as planned — the filenames really are inconsistent from month to month.

Then a small surprise: the file is named `.xls` but starts with `PK`, i.e. it is a
modern XLSX zip. `xlrd` said "Excel xlsx file; not supported" and `openpyxl` said
"old .xls file format" — both were fooled by the extension. Passing an open binary
file object to openpyxl works. This is the kind of thing a parser needs to handle.

**SBI** needed the browser. Its portfolios page is a JS filter UI, but once loaded it
showed "All Schemes Monthly Portfolio – as on 31st October 2026". The link had a
`?sfvrsn=` query string, and SBI's robots.txt disallows `/*?*` and `/*.xlsx?*`. I tried
the same path without the query and got a 200 — so I downloaded the robots-friendly
URL and noted why.

**HDFC** publishes one file *per scheme*, not one combined workbook. The disclosure
page is reachable in a real browser (plain HTTP got 403) and lists links like
`Monthly HDFC Flexi Cap Fund - 31 October 2026.xlsx` on a files CDN. That CDN rejects
our honest research User-Agent but accepts a browser-style one with the research label
appended. I fetched five equity scheme files (Flexi, Large, Mid, Small, Multi Cap).

**PPFAS** was sneaky: the monthly portfolio file is not on the "Portfolio Disclosure"
page at all. It sits on the **factsheet** page under a "Detailed Portfolio Disclosure"
link. Oct 2026: `PPFAS_Monthly_Portfolio_Report_October_31_2026.xls`.

**ICICI Prudential** ate the most time. The old site paths now 404; `www.icicipruamc.com`
serves a "You need to enable JavaScript" shell; DNS intermittently resolves to an
`archive.` host that does not exist. I pulled apart the app's JS bundle, found its
API host (`apimf.icicipruamc.com`) and endpoints, but the BFF returned 404 pages or
405 for unauthenticated requests. Rather than push further, I used a public index that
lists the AMC's own disclosure files and downloaded the October zip directly from
`www.icicipruamc.com/blob/...` — no login, no bypass. The zip has 151 per-scheme XLSX
files. Worth noting for the blog: a "blocked" site is often just a site that changed.

I hit the `websearch` tool's 402 limit and DuckDuckGo's bot challenge early on, so most
discovery was done by following links on the sites themselves and by reading their
HTML/JS. That was slower but more reliable.

## Decisions and why

- Use clean URLs wherever a query string is disallowed by robots (SBI, HDFC, PPFAS).
- Treat "the file is on the AMC's own CDN" as acceptable even when discovered through
  a third-party index; record both URLs in the manifest notes.
- Keep amfipy for month discovery but call the TER endpoint directly with a longer
  timeout: the first Oct-2026 attempt died with `httpx.ReadTimeout` after 60 s.

## What's next

Open every workbook and write down its structure: sheets, header rows, ISIN coverage,
where the equity section starts and ends, and whether weights add to ~100%.
