# Contract changes

Only the contract owner edits this file. Tracks propose changes here; they do not edit
contract files directly.

## 2026-11-22 — 1.0.0 (initial)

- Frozen v1.0 contract for Track A (pipeline) and Track B (engine).
- Datasets: `fund_master`, `plan_isins`, `holdings`, `ter`, `nav_history`, `aliases`,
  plus `manifest.json` per month.
- All changes within 1.x must be additive; breaking changes need 2.0 and an entry here.
- Benchmark fixed to HDFC Nifty 50 Index Fund Direct Growth, AMFI code 119063.

## 2026-11-24 — 1.0.1 (additive data)

- Two new rows in `ter` for `BENCH_NIFTY50_HDFC_DG` (`direct` 0.29%,
  `regular` 0.44%), sourced from AMFI TER for HDFC Nifty 50 Index Fund. No
  schema, unit or key change. The benchmark is a NAV reference and still has no
  holdings or `fund_master` AUM; only its published fee is now representable.
- Fixtures and the real 2026-10 curated month both carry the rows, so the
  benchmark-vs-portfolio fee analytic no longer depends on an adapter fallback.

## 2026-11-25 — 1.0.2 (additive data)

- A public CAS-driven watchlist of eight scheme ISINs is force-included in
  `fund_master`, `plan_isins` and `nav_history` even when the AMC or product
  category is outside the five-AMC top-150 screen. No schema or unit change.
- `fund_master.is_equity=False` marks ETF/gold watchlist rows that are valued
  from NAV only; they have no `holdings` rows by design and are exempt from the
  holdings-coverage warning. Equity watchlist funds remain `is_equity=True` and
  require disclosure parsers before their holdings are complete.
