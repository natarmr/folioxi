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
