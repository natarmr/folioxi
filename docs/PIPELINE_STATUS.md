# Pipeline status — Track A

Months curated: **2026-10** (complete) and **2026-09** (partial smoke run: only
the two manually supplied Bandhan/Motilal disclosures; five AMCs' September
files are JS-rendered and not discoverable headlessly — see `manual_steps.txt`).
Contract: **v1.0** frozen
(`docs/CONTRACT.md`, tag `contract-v1.0`). Review branch: **`track-a/pipeline-data`**;
the earlier self-authored-contract work is preserved on `backup/track-a-precontract`.

**Coverage: 148 / 150 core-universe schemes (98.7%); 153 / 158 portfolios overall
have holdings.** The remaining five are two unmapped disclosures and three
genuinely NAV-only gold/ETF funds. All 159 `fund_master` rows (including the
benchmark) are mapped and valued.

## Universe and coverage

Source: AMFI scheme-wise average AUM, quarter **Jul–Sep 2026** (as of 2026-09-30),
joined to NAVAll. The universe is the top **150** equity/index portfolios by AAUM
within the five target AMCs. An eight-ISIN CAS watchlist (contract 1.0.2) adds
Bandhan, Motilal Oswal, Mirae and Tata schemes plus ETF/gold products that would
otherwise fall outside that screen. Index funds are included, but 435 debt-index
rows (G-Sec, SDL, bond, CRISIL IBX, …) were excluded by name.

| AMC | Schemes in universe | Parsed with holdings | Notes |
|---|---:|---:|---|
| ICICI | 47 | 47 | 151 workbooks in one zip; one BRSR file has a repeated header |
| SBI | 36 | 36 | 119 sheets in one workbook; all quote percent |
| HDFC | 35 | 35 | 112 per-scheme files; equal-weight scale bug fixed |
| NIPPON | 29 | 28 | 108 scheme sheets in one XLSX named `.xls`; one MNC fund unmatched |
| PPFAS | 3 | 3 | 3 sheet-code aliases committed |
| BANDHAN (watchlist) | 1 | 1 | new parser, 91.28% equity weight |
| MOTILAL (watchlist) | 2 | 2 | one 93-sheet workbook, both target funds |
| MIRAE / TATA / SBI / HDFC / NIPPON (watchlist) | 5 | 2 | NAV-only ETF/gold rows; HDFC and Nippon ETFs still parse holdings |
| **Total** | **158** | **153** | plus 1 benchmark NAV series = 159 `fund_master` rows |

Not covered (all explained in `quality_report.json`):

| Scheme | Why |
|---|---|
| `INF179KC1AR9` HDFC YIELD FUND | no matching disclosure sheet found |
| `INF204KC1FO4` Nippon India MNC Fund | no matching disclosure sheet found |

TER covers 156/158 (98.7%); **daily** NAV history covers 159/159 (100%), with
79,475 rows across 524 dates (252 in the trailing year) and a hard cadence guard.
Manual steps owed: **0**.

## Alias table

- 7 committed aliases (`data/aliases_committed.csv`): 3 PPFAS sheet codes, plus
  SBI Smallcap, SBI Dividend Yield, ICICI Dividend Yield and Nippon Flexi Cap drift.
  All were reviewed before committing; none came from a fuzzy score.
- 148 disclosure schemes matched (142 exact-normalised, 6 manual). 169 unmatched
  disclosure schemes are mostly out-of-universe debt/ETF schemes.
- Fuzzy suggestions are written to `data/curated/2026-10/unmatched.csv` with scores.
  A near-miss was caught where "Nifty 500" scored 0.98 against "Nifty 50" — this is
  why fuzzy matches are never auto-accepted.

## Stock canonicalisation

1,116 distinct stock ISINs, 2,093 raw spellings; **59.6%** of ISINs have more than
one name. One canonical name per ISIN is in `stocks.csv`; every raw spelling is kept
in `stock_names.csv`, and `holdings.canonical_name` uses the canonical choice.

## Validation summary

From `data/curated/2026-10/quality_report.json`:

- Hard failures: **0**; warnings: **1**; passed checks: **468**.
  The only remaining warning is `INF204KC1FO4` Nippon India MNC Fund: its
  disclosure sheet is genuinely absent from Nippon's October workbook.
- Replaced from previous month: 0 (this is the first curated month).
- Warnings: 4 coverage gaps across 3 schemes — HDFC Yield Fund and Nippon MNC
  Fund have no disclosure sheet (holdings + TER), plus 2 TER-only gaps.
- Levels are recorded in code (`validation.LEVELS`) and in the quality report:
  hard = weight sum 80–105% of NAV, 12-char ISIN, positive weight, official
  contract validation; warn = ±30% row drift, missing TER/NAV.
- Contract datasets all pass `fundface.contract.validate_dataset`.

## Fetching and manual steps

- Disclosure URLs are scraped from each AMC's own page, never templated. HDFC's page
  embeds 112 October file URLs in JSON; all 112 downloaded with 0 failures.
- Politeness: descriptive User-Agent, 1.2 s per host, hash/ETag caching, 3 retries
  with exponential backoff, resumable per-scheme files, SHA-256 dedupe of copies.
- Blocked hosts would be logged in `manual_steps.txt` with the exact URL and target
  filename. This month the file is empty. No protection is circumvented.

## Scheduling / datacenter blocking

- `.github/workflows/monthly-pipeline.yml` runs on the 3rd, 8th and 13th (retry
  window) plus manual dispatch. The pipeline is idempotent, so later runs are no-ops.
- **Result: not verified.** This repo has no GitHub remote, so a hosted-runner probe
  could not be run locally. Local HTTP from this machine succeeded (HDFC page HTTP
  200, 112/112 downloads). The workflow records HTTP status from the actual runner
  on every run in `docs/runtime/reachability.txt`.
- Fallback if datacenter IPs are blocked: run `pipeline run` locally on a schedule,
  or move the job to a self-hosted runner. No IP/proxy evasion is attempted.

## Known gaps

1. **Universe scope (partially addressed):** the five-AMC top-150 remains the
   ranked core, but contract 1.0.2 force-includes a public CAS-driven watchlist
   of eight ISINs from Bandhan, Motilal Oswal, Mirae, Tata, SBI, HDFC and Nippon.
   Five ETF/gold products are `is_equity=False` and NAV-only; the three equity
   funds still need Bandhan and Motilal Oswal disclosure parsers. A true global
   top-150 across ~25 AMCs would need ~20 more parsers and stays out of scope.
2. **NAV cadence — resolved:** month-end sampling was replaced by bounded,
   cached AMFI history chunks with a 60 s timeout and a hard validation guard.
   `nav_history` is now a daily trading series.
3. **NSDL → AMFI bridge:** deferred by decision. TER is joined by normalised scheme
   name inside the universe; unmatched TER rows are reported, never given a fee.
4. **Bad-month fallback:** only 2026-10 is curated, so a hard-failed scheme had no
   previous month to fall back to. From the second month onward the guard is active.
5. **AMFI AUM units:** the API reports ₹ lakh; the pipeline divides by 100 for
   `aum_cr` (₹ crore).
6. Mojibake from some AMC sheets is preserved in `raw_name`; `canonical_name` picks
   the cleanest spelling per ISIN.

## Reproduce

```bash
uv sync --frozen
uv run pytest                              # 50 tests
uv run pipeline run --month 2026-10        # no-op if inputs unchanged
uv run pipeline run --month 2026-10 --resume
```
