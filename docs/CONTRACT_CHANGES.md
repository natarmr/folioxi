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

## 2026-11-27 — proposed (NOT applied; awaiting contract owner)

- **1.x proposal — full-row validation.** `loader.validate_dataset` currently
  iterates `rows[:2000]` (`src/fundface/contract/loader.py:67`), so field-level
  pydantic checks (ranges, enums, nullability, dtypes) are not applied to rows at
  index >= 2000, although column-presence and duplicate-PK checks cover the whole
  frame. The committed 2026-10 manifest records 12,304 holdings and 79,475
  nav_history rows, so the skipped tail is operative.
- Proposed change: validate **every** row while retaining the documented schema,
  units and keys (no breaking change). Performance can be preserved with a
  vectorised/dtype pre-pass, but the contract must not silently accept a
  field-invalid tail row. Add a regression test with a violation at index 2000.
- This is a frozen-contract file, so the change is only proposed here. The
  contract owner must apply it and bump the version before `loader.py` or the
  fixtures change.
