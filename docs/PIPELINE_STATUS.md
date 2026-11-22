# Pipeline status — Track A

Month curated: **2026-10** (latest available at run time). Contract: **v1.0** frozen
(`docs/CONTRACT.md`, tag `contract-v1.0`). Branch for review: **`track-a/pipeline-data`**;
the earlier self-authored-contract work is preserved on `backup/track-a-precontract`.

## Universe and coverage

Source: AMFI scheme-wise average AUM, quarter **Jul–Sep 2026** (as of 2026-09-30),
joined to NAVAll categories. The contract universe is the top **150** equity/index
portfolios by AAUM **within the five target AMCs**. Index funds are included because
NAVAll files them under "Other Scheme - Index Funds".

| AMC | Schemes in universe | Disclosure files parsed | Schemes with holdings | Notes |
|---|---:|---:|---:|---|
| ICICI | 47 | 151 xlsx in one zip | TBD | one BRSR workbook with repeated header |
| HDFC | 38 | 112 per-scheme files | TBD | bulk fetch, resumable; REITs inside equity section |
| SBI | 35 | 119 sheets in one workbook | TBD | all sheets quote percent; grand-total probe used |
| NIPPON | 27 | 108 scheme sheets in one xls | TBD | XLSX bytes named `.xls` |
| PPFAS | 3 | 7 sheets in one xls | TBD | 3 sheet-code aliases committed |
| **Total** | **150** | **153 files** | **TBD** | |

Coverage: **TBD%** of universe schemes have holdings. TER coverage TBD, NAV coverage
TBD. Manual steps owed: **TBD**.

## Alias table

- Committed aliases: 3 (PPFAS sheet codes PPFCF / PPTSF / PPLCF), all human-reviewed.
- Disclosure-level alias match rate: TBD.
- Fuzzy suggestions are written to `data/curated/2026-10/unmatched.csv` with scores;
  none is accepted automatically.

## Validation summary

From `data/curated/2026-10/quality_report.json`:

- Hard failures: TBD; warnings: TBD; passed checks: TBD.
- Replaced from previous month: TBD; explained exceptions: TBD.
- Levels are recorded in code (`src/fundface/pipeline/validation.py`) and in the
  quality report: hard = weight sum 85–105% of NAV, 12-char ISIN, positive weight,
  official contract validation; warn = ±30% row drift, missing TER/NAV.
- Duplicate `(month, scheme, ISIN)` pairs are aggregated by summed `weight_pct`
  and counted in the report; they are never silently dropped.

## Fetching and manual steps

- Disclosure URLs are scraped from each AMC's own page, never templated. HDFC's page
  embeds 112 October file URLs in JSON; all 112 downloaded with 0 failures.
- Politeness: descriptive User-Agent, 1.2 s per host, hash/ETag caching, 3 retries
  with exponential backoff, resumable per-scheme files.
- Any blocked host is logged to `data/curated/2026-10/manual_steps.txt` with the exact
  URL and target filename. No protection is circumvented.

## Scheduling / datacenter blocking

- `.github/workflows/monthly-pipeline.yml` runs on the 3rd, 8th and 13th (retry
  window) and on manual dispatch. The pipeline is idempotent, so later runs are no-ops.
- **Result: not verified.** This repo has no GitHub remote, so a hosted-runner probe
  could not be run locally. Local HTTP from this machine succeeded (HDFC page HTTP
  200, 112/112 file downloads). The workflow records HTTP status codes from the
  actual runner on every run in `docs/runtime/reachability.txt`.
- Fallback if datacenter IPs are blocked: run `pipeline run` locally on a schedule,
  or move the job to a self-hosted runner. No IP/proxy evasion is attempted.

## Known gaps

1. **Universe scope:** a global top-150 equity portfolio ranking spans ~25 AMCs;
   only ~20–31% sits in the five target AMCs. Covering it would require ~20 more
   AMC parsers and disclosure scrapers, so 90% coverage is defined against the
   five-AMC universe. Track B can still consume all curated datasets.
2. **NSDL → AMFI bridge:** deferred by decision. TER is joined to schemes by
   normalised name inside the universe; unmatched TER rows are reported and never
   given a fabricated fee.
3. **Historical months:** only 2026-10 is curated. The bad-month guard needs a
   previous month's Parquet to be present before it can replace a failed scheme.
4. **NAV cadence:** AMFI's per-scheme history endpoint timed out on multi-year
   ranges, so `nav_history` is sampled at **month ends** (25 dates, 2024-10..2026-10)
   via AMFI's all-NAV-by-date endpoint. It is not a daily series. This is sufficient
   for month-end SIP XIRR and monthly volatility, but not for daily risk measures.
5. **AMFI AUM units:** the API reports ₹ lakh; the pipeline divides by 100 to store
   `aum_cr` in ₹ crore.
5. Mojibake from some AMC sheets is preserved in `raw_name`; `canonical_name` uses
   the cleanest spelling for the ISIN.

## Reproduce

```bash
uv sync --frozen
uv run pytest
uv run pipeline run --month 2026-10            # no-op if inputs unchanged
uv run pipeline run --month 2026-10 --resume   # regenerate from cache
```
