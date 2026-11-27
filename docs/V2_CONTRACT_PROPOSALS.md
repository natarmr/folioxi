# v2 contract proposals — additive 1.x only (awaiting owner approval)

These are **proposals**. No contract file, `CONTRACT_CHANGES.md`, schema or
fixture has been edited. Per `docs/CONTRACT.md`, the contract owner reviews
these and applies accepted entries to `docs/CONTRACT_CHANGES.md` and the frozen
files. Nothing here removes, renames, tightens or reinterprets anything in v1.0.

## Why additive is enough

`fund_master.amc` is a plain `str` in `schemas.py`, so new AMC names are new
rows, not an enum break. `holdings.instrument_type` is a `Literal`, so debt and
demat instruments must **not** be pushed into `holdings` — they go into new
datasets instead. `plan_isins`, `nav_history`, `aliases` and `ter` all accept
new rows with the existing keys and units. No unit, key, column or nullability
change is needed.

## Proposed 1.0.3 — wider AMC coverage (data only)

- New rows in `fund_master`, `plan_isins`, `nav_history`, `ter` and `aliases`
  for schemes from AMCs beyond the current five. `amc` uses the same short
  uppercase code convention (e.g. `MOTILAL`, `BANDHAN`, `MIRAE`, `TATA`).
- New `category` strings for AMFI categories already encountered in the CAS
  watchlist; these are descriptive strings, not a validated enum.
- No change to PKs, units (`weight_pct`, TER and AUM stay as published), or the
  `residual_pct = 100 - Σweight_pct` rule.
- Selection is CAS-frequency-first, with the existing 148/150 core universe
  protected; fuzzy suggestions remain manual-only.

## Proposed 1.0.4 — debt/hybrid and demat as new datasets

New datasets only; `holdings` keeps its equity-like-only rule and
`fund_master.residual_pct` keeps its meaning.

### `debt_holdings` (new dataset)

| Column | Dtype | Null? | Semantics |
|---|---|---|---|
| `month` | string | no | PK part 1, `YYYY-MM` |
| `scheme_id` | string | no | PK part 2, FK to `fund_master` |
| `security_isin` | string | yes | PK part 3; null when the disclosure has no ISIN |
| `security_name` | string | no | As published |
| `security_type` | string | no | e.g. `corporate_bond`, `gsec`, `sdl`, `money_market`, `reit_invit` |
| `weight_pct` | float64 | no | Percent of NAV, same unit as `holdings` |
| `rating` | string | yes | Published credit rating, if any |

Rows without an ISIN are keyed by `(month, scheme_id, security_name)`; the
loader must define that fallback explicitly when this dataset is accepted.

### `demat_holdings` (new dataset)

| Column | Dtype | Null? | Semantics |
|---|---|---|---|
| `as_of` | date | no | Valuation date |
| `stock_isin` | string | no | PK part 1; 12-char ISIN |
| `quantity` | float64 | no | Units held |
| `avg_price` | float64 | yes | As published, if available |

Deliberately **no investor/folio column**: this is public instrument data only.

### `fund_master` additions

- Debt/hybrid schemes appear as ordinary rows with `is_equity=False`. For those
  rows `equity_weight_sum_pct = 0` and `residual_pct = 100` under the existing
  definition; their composition lives in `debt_holdings`, not in `holdings`.
- A hybrid scheme that publishes both equity and debt sections gets one
  `fund_master` row plus rows in both `holdings` and `debt_holdings`.

## Explicitly not proposed

- No `2.0`, no column removal/rename, no unit change, no nullability tightening.
- No new value inside the `holdings.instrument_type` or `plan`/`option` literals.
- No synthetic cash row, no synthetic holdings for NAV-only ETF/gold products.
- No changes to `src/fundface/contract/`, `tests/fixtures/curated/` or
  `CONTRACT_CHANGES.md` until the owner accepts these entries.

## Impact on the v2 website

The browser needs `debt_holdings` and `demat_holdings` only if v2 scores them;
the first release can ship with the existing six equity stats while these
datasets accumulate. Since the datasets are additive, the static web export can
ignore them until a stat consumes them.
