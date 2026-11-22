# Data contract v1.0

**Status:** frozen for Track A (pipeline) and Track B (engine). Both tracks consume
`src/fundface/contract/` and do not re-implement loading or validation.

**Storage:** Parquet under `DATA_ROOT/<YYYY-MM>/<dataset>.parquet`, plus
`DATA_ROOT/<YYYY-MM>/manifest.json`. `DATA_ROOT` defaults to
`tests/fixtures/curated` (committed fixtures); production sets it to
`data/curated`. Non-monthly datasets (`fund_master`, `plan_isins`, `nav_history`,
`aliases`) are snapshotted into every month folder so each month is self-contained.

**Reference month for v1:** `2026-10` (holdings month). NAV history runs through
2026-11-22; TER month is 2026-10. Months are strings `YYYY-MM`. Dates are ISO `YYYY-MM-DD`.

## Datasets

### `fund_master` — one row per underlying portfolio (all plans collapsed)

| Column | Dtype | Null? | Semantics |
|---|---|---|---|
| `scheme_id` | string | no | **PK.** Stable portfolio ID, e.g. `HDFCEQ`, `PPFCF`. Does not encode plan or option. |
| `amc` | string | no | One of `NIPPON`, `HDFC`, `SBI`, `ICICI`, `PPFAS` (plus benchmark AMC). |
| `scheme_name` | string | no | Canonical disclosure name, including category parentheses as published. |
| `category` | string | no | Normalised AMFI category, e.g. `Flexi Cap Fund`, `Small Cap Fund`, `ELSS`. |
| `subcategory` | string | yes | Raw AMFI category label when more specific than `category`. |
| `is_equity` | bool | no | True for v1 categories: large/mid/small/flexi/multi/ELSS/index. |
| `aum_cr` | float64 | **yes** | Average AUM in ₹ crore. Null allowed: AUM source is not fetched yet; Track A populates it. Engine must handle null. |
| `aum_asof` | date | yes | As-of date for `aum_cr`. |
| `equity_weight_sum_pct` | float64 | no | Sum of `holdings.weight_pct` for this scheme/month. |
| `residual_pct` | float64 | no | `100 - equity_weight_sum_pct`. Cash, debt, money-market, T-bills, REITs/InvITs, derivatives and net current assets are **excluded** from `holdings`; this column is the only representation of that remainder. It is not attributed to any stock. |
| `is_benchmark` | bool | no | True for the chosen benchmark row. |

### `plan_isins` — the CAS join table

| Column | Dtype | Null? | Semantics |
|---|---|---|---|
| `mapping_id` | string | no | **PK.** `"<amfi_code>|<isin>"` or `"<amfi_code>|NA"` when no ISIN exists. |
| `scheme_id` | string | no | FK to `fund_master.scheme_id`; all ISINs of a portfolio point to one row. |
| `amfi_code` | string | no | AMFI scheme code from `NAVAll.txt`. |
| `isin` | string | yes | `INF...` 12-char scheme ISIN; growth or reinvestment. CAS identifies a scheme by this. |
| `key_type` | string | no | `growth_isin` / `reinvestment_isin` / `amfi_code_only`. |
| `plan` | string | no | `direct` / `regular` / `unknown`. |
| `option` | string | no | `growth` / `idcw` / `other` / `unknown`. |

Direct vs Regular and Growth vs IDCW share one portfolio and therefore one `scheme_id`.

### `holdings` — equity-like rows only

| Column | Dtype | Null? | Semantics |
|---|---|---|---|
| `month` | string | no | **PK part 1**, `YYYY-MM`. |
| `scheme_id` | string | no | **PK part 2**, FK to `fund_master`. |
| `stock_isin` | string | no | **PK part 3.** 12-char stock ISIN. `INE...` = India-listed; other prefixes = foreign. Never a name. |
| `raw_name` | string | no | Instrument name as published by the AMC (may contain `Ltd.` variants or mojibake). |
| `canonical_name` | string | no | Cleaned display name; display only, never a join key. |
| `industry` | string | yes | AMC industry/rating label. |
| `weight_pct` | float64 | no | Weight as **percent of NAV**: `9.28` means 9.28%. Range 0 < w ≤ 100. Engine must divide by 100 where fractions are needed. |
| `quantity` | float64 | yes | Units held, as published. |
| `market_value_lakhs` | float64 | yes | Market value in **₹ lakh** (1 lakh = 100,000). |
| `instrument_type` | string | no | `equity` / `foreign` / `reit_invit` / `other`. |
| `is_foreign` | bool | no | True when `stock_isin` does not start with `INE`. Foreign holdings are **included and flagged** (decision 2026-11-22). |
| `source_row` | int64 | yes | Original sheet row for audit. |

**Exclusion rule (Track A must implement):** keep rows only when the *top-level*
disclosure section contains `equity` and not `reit|derivative|future|option`; require a
valid 12-char ISIN; drop subtotal/total/TREPS/repo/cash/T-bill/MF-unit rows (no ISIN);
drop negative weights. Non-INE equity rows are retained as `instrument_type='foreign'`.
The sum of retained weights may therefore be < 100%; see `fund_master.residual_pct`.

### `ter` — post-2026 restructured expense ratios

| Column | Dtype | Null? | Semantics |
|---|---|---|---|
| `month` | string | no | **PK part 1**, `YYYY-MM`. |
| `scheme_id` | string | no | **PK part 2**, FK to `fund_master`. |
| `plan` | string | no | **PK part 3**, `direct` / `regular`. |
| `base_ter_pct` | float64 | yes | Base Expense Ratio (BER). Never use alone as fee drag. |
| `brokerage_pct` | float64 | yes | Brokerage cost. |
| `transaction_cost_pct` | float64 | yes | Transaction cost. |
| `statutory_levies_pct` | float64 | yes | Statutory levies incl. GST. |
| `total_ter_pct` | float64 | no | Sum of the four components. **Fee-drag input** for the plan held. |

Source is AMFI TER, keyed by NSDL code in the raw file; Track A resolves NSDL→`scheme_id`
by name for the curated dataset. NSDL/CDSL mapping for CAS parsing is deferred; v1 is
CAMS/KFintech CAS only.

### `nav_history` — daily NAV for in-universe schemes and the benchmark

| Column | Dtype | Null? | Semantics |
|---|---|---|---|
| `date` | date | no | **PK part 1.** Trading date. |
| `amfi_code` | string | no | **PK part 2.** AMFI scheme code (equals AMFI `nav_id`). |
| `scheme_id` | string | yes | FK to `fund_master`; null only for benchmark rows. |
| `nav` | float64 | no | Per-unit NAV in ₹. |
| `plan` | string | no | `direct` / `regular` / `unknown`. |
| `option` | string | no | `growth` / `idcw` / `other` / `unknown`. |
| `is_benchmark` | bool | no | True for benchmark series. |

**Benchmark (recorded decision):** `HDFC Nifty 50 Index Fund - Direct Plan - Growth
Option`, AMFI code **119063**, `scheme_id=BENCH_NIFTY50_HDFC_DG`. It is the RET reference
for XIRR on identical cash flows.

### `aliases` — scheme-name drift resolution

| Column | Dtype | Null? | Semantics |
|---|---|---|---|
| `variant_name` | string | no | **PK.** A name appearing in NAV/CAS/TER that differs from the canonical name. |
| `scheme_id` | string | no | FK to `fund_master`. |
| `match_score` | float64 | no | Normalised-token similarity in [0, 1]. |
| `method` | string | no | `fuzzy` / `manual` / `erstwhile`. |

Engine resolves a CAS name to `scheme_id` via `plan_isins` first, then `aliases`.

### `manifest.json` — per-month provenance

Keys: `contract_version` (`"1.0"`), `pipeline_version` (string, set by Track A),
`source_month`, `generated_at` (ISO timestamp), `input_hashes` (source → sha256),
`row_counts` (dataset → int), `quality_summary` (weight sums, invalid ISINs, duplicate
keys, foreign count), `benchmark` ({`scheme_id`, `amfi_code`, `name`}).

## Change rules

1. Within major version 1, **changes are additive only**: new nullable columns, new
   datasets, new enum values that are supersets, new aliases. Never remove or rename a
   column, tighten nullability, change a unit, or reinterpret a key.
2. A breaking change requires a **major version bump** (2.0) and a dated entry in
   `docs/CONTRACT_CHANGES.md` describing the change, why, and migration steps.
3. Neither track may edit `docs/CONTRACT.md`, `docs/CONTRACT_CHANGES.md`,
   `src/fundface/contract/`, or committed fixtures. Propose changes through an entry in
   `docs/CONTRACT_CHANGES.md`; the contract owner applies them.
4. Fixtures are the default `DATA_ROOT`; they are public data and may be replaced by a
   larger curated snapshot only by the contract owner.

## Ownership

| Area | Owner |
|---|---|
| `src/fundface/ingest`, `parsers`, `pipeline`, `.github/workflows` | Track A (`track-a/pipeline`) |
| `src/fundface/engine`, `api` | Track B (`track-b/engine`) |
| `src/fundface/contract`, `docs/CONTRACT*`, `tests/fixtures/curated` | Contract owner (shared, frozen) |
| `devlog/A-*.md` / `devlog/B-*.md` | respective track |
