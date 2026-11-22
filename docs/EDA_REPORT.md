# EDA report

Data: Oct 2026 disclosures for 5 AMCs, AMFI NAVAll (NAV dates to 22 Nov 2026), AMFI TER
(Oct and Nov 2026). All facts below were computed by scripts in `scripts/` and
`src/fundface/eda/` against raw files in `data/raw/`. Intermediate outputs are in the
gitignored `data/interim/`.

## 1. Verdict

**v1 is data-feasible as scoped.** All five AMCs, NAVAll and TER were fetched; 390 scheme
workbooks parsed with zero parse errors. **The biggest risk is the CAS-scheme → holdings
name join**: it works for ~98% of schemes present in the parsed universe but needs alias
handling for renames, and HDFC publishes one file per scheme (92 equity schemes), so a
full universe means ~90 downloads a month. AUM is absent from both NAVAll and TER, so
the top-150 fund list needs one extra source (AMFI AUM).

## 2. Per-AMC table

| AMC | File format | Structure / header row | Weight units | ISIN cov. | Weight sum (all / equity, median) | Duplicates | Merged cells | Parser difficulty | Est. effort | Blockers |
|---|---|---|---|---|---|---|---|---|---|---|
| Nippon | `.xls` name, XLSX bytes | 109 sheets (Index + 1/scheme); header row 4 | fraction of NAV; values ₹ lakh | 95.9% | 0.988 / 0.996 | 0 | 5/sheet | 2/5 | 0.5 day | link names change monthly |
| HDFC | `.xlsx`, one file per scheme | 1 sheet/file; header row 5; extra Coupon column | **percent** (÷100); values ₹ lakh | 100% | 0.966 / 0.954 | 0 | 10/sheet | 3/5 | 1 day (bulk fetch) | CDN 403s non-browser UA; robots.txt 403; only 5 equity files fetched |
| SBI | `.xlsx`, all schemes | 120 sheets (Index + 119); header row 6; BRSR columns | **mixed** percent/fraction per sheet; values ₹ lakh | 85.8% | 0.976 / 0.977 | 0 | 4/sheet | 3/5 | 1 day | mixed weight units; debt sheets can sum 2.76 |
| ICICI | `.zip` of 151 `.xlsx` | 1 sheet/file; header row 4 | fraction; values ₹ lakh | 91.9% | 0.981 / 0.985 | 0 | 10/sheet | 2/5 | 0.5 day | old site paths 404; file found via public index on AMC CDN |
| PPFAS | `.xls` (BIFF-compatible) | 7 sheets (1/scheme); header row 4 | fraction; values ₹ lakh | 85.1% | 0.973 / 0.769¹ | 0 | 14/sheet | 2/5 | 0.5 day | monthly file linked from factsheet page, not disclosure page |

¹ PPFAS file contains 6 debt/hybrid schemes plus 1 flexi-cap equity scheme; the median
includes those. Flexi Cap equity alone sums to 0.867 (listed equity 0.753 + foreign
equity 0.101 + unlisted/other small weights).

**Totals parsed:** 21,686 holding rows, 15,849 equity rows, 0 parse errors, 0 duplicate
(scheme, ISIN) pairs. Weights are % of NAV (normalised to a 0–1 fraction); market
values are ₹ lakh in all five formats. ISIN, instrument name, industry/rating, quantity
and %-to-NAV are present in all five, with column order differing. Genuine BIFF `.xls`
files exist (PPFAS) and XLSX files are sometimes named `.xls` (Nippon), so readers must
sniff the ZIP magic `PK`, not the extension.

**Equity boundaries and non-equity rows (verified examples):**

- Section headers are text-only rows: `Equity & Equity related`, `(a) Listed /
  awaiting listing on Stock Exchanges`, `Debt Instruments`, `Money Market Instruments`,
  `Others`, `Derivatives`, `Treasury Bill`.
- Nippon GF: equity 5–107, `(b) UNLISTED` 108, money market 112, `OTHARS`/cash 116+,
  derivatives disclosure 148+.
- PPFAS PPFCF: listed equity 6–40 (subtotal 0.7525), REITs 66–70, unlisted 71,
  **foreign equity 74–80 (0.1007)**, money market 84, T-bills 128, mutual fund units
  136, derivatives 146+, negative futures subtotal −0.0134 at row 172.
- SBI SMEEF: equity 8–64, debt 65, money market 79, T-bills 84, `Others`/MF units 92,
  net current assets 105.
- HDFC Flexi: equity 6–92 (0.954), REITs 93–96, debt 98, money market 106, others 111.
- ICICI Flexi: equity 5–87 (0.9754), debt 88, money market 104, T-bills 110, REITs 120,
  others/cash margin 126, futures 134.
- **Rule:** track a top-level section and append subsection labels; keep rows only when
  the top-level section contains `equity` and not `reit|derivative|future|option`. Cash,
  TREPS/repo, T-bills, MF units and net current assets have no ISIN and are dropped by
  the ISIN regex. Negative derivative weights must be excluded before overlap.

**Data-quality outliers are out of scope:** the only weight sums far from 100% are debt
funds (SBI Overnight 2.76, Nippon Overnight 0.060, ICICI Overnight 0.038) — all excluded
from v1. Null names are rare (0–15 rows, mostly dashes in ICICI). Name variants include
`HDFC Bank Ltd.` with a mojibake character in HDFC files.

## 3. Join findings

### Stock identity (verified)

| Metric | Value |
|---|---|
| Distinct stock ISINs | 3,604 |
| Distinct instrument names | 3,617 |
| ISINs with >1 name variant | 1,257 (34.9%) |
| Names mapping to >1 ISIN | 449 (12.4%) |
| Example name drift | `BSE Limited` / `Bombay Stock Exchange Limited (BSE)` / `BSE Ltd.` → `INE118H01025` |
| Example ambiguous name | `Union Bank of India` → 19 different ISINs (bond/CCPS series) |

**Decision:** join on ISIN. A name join would merge distinct debt securities and miss
~35% of equity stocks that use `Ltd.` vs `Limited` spellings across AMCs. The ambiguous
names are mostly debt instruments, which v1 excludes, but the risk is real enough to
make ISIN the primary key.

### CAS scheme → holdings sheet (verified, the key join)

- AMFI NAVAll has 14,481 rows / 14,481 scheme codes / 57 AMCs and **18,288 distinct
  scheme ISINs** across growth + reinvestment columns; 3,454 are equity ISINs.
- NAVAll lists Direct/Regular and Growth/IDCW as separate codes with separate ISINs;
  472 of 599 (AMC, scheme-name) groups have exactly 6 ISINs. **They share one portfolio**,
  so the join must collapse plan/option before it reaches holdings.
- Test: 107 equity ISINs from the 5 target AMCs, AMC-aware fuzzy name match (normalised
  tokens, ratio ≥ 0.84) against parsed holdings names:

| Outcome | Count | Share |
|---|---|---|
| Matched | 88 | 82.2% of sample |
| No plausible same-AMC candidate (HDFC coverage: only 5 of 92 equity schemes fetched) | 17 | 15.9% |
| **Real name drift** | 2 | 1.9% |

**Match rate among schemes with a plausible candidate present: 88/90 = 97.8%.** By AMC:
ICICI 36/36, PPFAS 3/3, SBI 24/25, Nippon 19/20, HDFC 6/23 (coverage-limited).

Failure cases: `SBI Small Cap Fund` (NAV) vs sheet name `SBI Smallcap Fund`;
`Nippon India Flexi Cap Fund` vs a drifted holdings name; NAV names containing
`(erstwhile Bluechip Fund)` / `(erstwhile Value Discovery Fund)` need alias stripping;
mojibake in HDFC instrument names. No scheme was wrongly matched to a different AMC
after the AMC filter was added (a naive global match did produce such false positives).

## 4. TER and NAV findings

**TER month:** both **Oct 2026** and **Nov 2026** are available. Oct covers 1–31 Oct
(64,579 rows, 2,190 schemes); Nov covers 1–22 Nov (42,546 rows, 2,205 schemes). Use
**Oct 2026** for v1 to match the holdings month.

**2026 restructured columns (15 total):** `NSDL Scheme Code`, `Scheme Name`,
`Scheme Type`, `Scheme Category`, `TER Date`, then for each of Regular and Direct:
`Base Expense Ratio (BER) (%)`, `Brokerage cost (%)`, `Transaction Cost incurred for
the purpose of execution of trade (%)`, `Statutory Levies (including GST) (%)`,
`Total TER (%)`. Verified: the four components sum to Total TER exactly (median abs
difference 0.0000 pp).

| Equity schemes (latest row each) | Oct 2026 (787) | Nov 2026 (796) |
|---|---|---|
| Regular BER median | 1.62% | 1.62% |
| Regular **Total TER** median | **2.15%** | **2.14%** |
| Direct BER median | 0.63% | 0.62% |
| Direct **Total TER** median | **1.01%** | **1.00%** |
| Regular − Direct median | 1.05 pp | 1.04 pp |

**Plain language:** a fund's expense ratio is the yearly slice of its assets that pays
for management and running costs. Since the 2026 restructure, the headline "base"
ratio no longer includes brokerage and statutory levies. An investor actually bears all
four pieces. **Recommended fee-drag input: the *Total TER* column for the plan shown in
the CAS (Direct or Regular), Oct 2026.** Using BER alone would understate a typical
regular-plan cost by about 0.53 pp (~25% of the true 2.15%). The TER file is keyed by
**NSDL Scheme Code**, not AMFI code or ISIN — that join was *not* tested (open question).

**NAVAll quirks (verified):** 5,633 rows are >7 days stale (dates back to 2008), 241
have zero NAV, 5,712 have blank Plan and 5,716 blank Option, 801 lack a growth ISIN,
378 name segregated/illiquid portfolios. Only 712 rows carry the latest NAV date.
Category labels alternate between `Equity Scheme -` and `Equity Schemes -`.
**Filter rules:** parse `DD-Mon-YYYY`, keep latest row per scheme code, drop NAV ≤ 0,
drop names containing `segregat|illiquid`, require an `INF`-prefixed growth ISIN for
the CAS join, and keep raw Plan/Option for the portfolio-collapse step.

## 5. Fund universe

There are **2,440 equity-category schemes** in NAVAll; **1,113** fall in v1's categories
(large/mid/small/flexi/multi/ELSS/index). **AUM is in neither NAVAll nor TER** (verified
by column inspection), so the fetched sources cannot rank funds by size.

**Proposed method:** (1) filter NAVAll to equity categories above and normalise the
singular/plural category labels; (2) keep latest NAV, NAV > 0, non-segregated rows;
(3) collapse plan/option to one underlying portfolio; (4) rank by **AMFI Average AUM
(fund-wise)** — available from AMFI's `/api/average-aum-fundwise`, wrapped by the
already-installed `amfipy`, no new vendor; (5) take the top 150, force representation of
the 5 parsed AMCs, then intersect with schemes whose holdings sheet actually parsed.
**Draft list size: 100–150 funds.** This AUM fetch is *proposed, not performed*.

## 6. Smoke test

Pairwise overlap = Σ min(weight) over shared ISINs, equity rows only, PPFAS Flexi Cap
vs HDFC Flexi Cap:

| Fund | Stocks | Equity weight sum |
|---|---|---|
| Parag Parikh Flexi Cap (`PPFCF`) | 55 | 0.867 |
| HDFC Flexi Cap (`HDFCEQ`) | 83 | 0.954 |

**Shared ISINs: 20. Overlap = 0.3036 (30.4%).** Top shared names: HDFC Bank (0.0579
contribution), ICICI Bank (0.0548), Kotak Bank (0.0375), Bharti Airtel (0.0307), Axis
Bank (0.0279). Control pair HDFC Flexi vs HDFC Small Cap: **0.0297 (3.0%)**.

Sanity check: both are large-cap-heavy flexi funds, so ~30% overlap with big banks and
IT names shared is plausible; the small-cap control is very low as expected. This is a
feasibility check only — no scoring was built.

## 7. Proposed canonical schema

| Table | Key | Columns |
|---|---|---|
| `fund_universe` | `scheme_id` | amc, amfi_code, isin_growth, isin_reinvest, name, plan, option, category, aum, as_of_month |
| `holdings` | (as_of_month, amc, scheme_id, isin) | isin, name, industry, quantity, market_value_lakhs, weight, section, source_row |
| `stock_master` | `isin` | canonical_name, sector, first_seen |
| `fund_alias` | (nav_isin, variant_name) | canonical_scheme_id, match_score, method |
| `ter` | (month, scheme_code, plan) | ber, brokerage, transaction_cost, statutory_levies, total_ter |

Weights stored as fractions 0–1; months as `YYYY-MM`; all source rows keep `source_row`
for audit. `fund_alias` captures the 2 name-drift cases and the "erstwhile" renames.

## 8. Parser plan and monthly validation

**Recommended order:** Nippon → ICICI → PPFAS → SBI → HDFC (most uniform to most
fragmented; HDFC last because it needs a per-scheme download loop).

**Validation gates per scheme file (fail loud, do not hand-edit data):**
1. Header row found with ISIN + %-to-NAV columns.
2. Equity weight sum in **0.90–1.05** (after section filter and unit normalisation).
3. All equity ISINs match `^[A-Z]{2}[A-Z0-9]{9}[0-9]$`; equity stocks should start `INE`.
4. Zero duplicate (scheme, ISIN) pairs.
5. Row count within **±20%** of last month's file for the same scheme.
6. At least one equity section header and one non-equity section header seen.
7. Section coverage: non-equity rows must not leak into equity (reit/derivative terms).

## 9. Open questions and manual steps

**No manual downloads are owed for this run** — all seven targets were fetched. For a
future month where a host blocks access, fallback locations are in `DATA_SOURCES.md`.

For you:
1. Approve AMFI **Average AUM** as the universe-ranking source (one extra API call).
2. Approve bulk-downloading HDFC's ~92 equity scheme files for a full universe; only 5
   were fetched here.
3. How should TER's **NSDL Scheme Code** be joined to AMFI scheme code/ISIN? We have not
   validated that bridge.
4. Should PPFAS's **foreign equity ISINs** (10.1% of that portfolio) count toward DIV/
   CON/RSK, or should v1 stay India-listed only?
5. Confirm the shareable card may encode only derived stats, never raw holdings.

## Verified vs assumed

**Verified:** all workbook structures, column names, units, section boundaries, ISIN
coverage, duplicates, weight sums, NAV/TER quirks, the two joins' numbers and the overlap
smoke test. **Assumed (not verified):** that the Oct 2026 holdings month is the right
pairing for the card; that 100–150 funds is enough coverage for 1,000 users; that AMFI
AUM will be obtainable and joinable; that NSDL↔AMFI scheme codes can be mapped. No
assumption above was used to alter data or make a number pass.
