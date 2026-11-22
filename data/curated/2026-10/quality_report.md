# Quality report — 2026-10

Run `2026-10-20261122T191822Z-be0f5c` at 2026-11-22T19:20:11+00:00.

- Hard failures: **1**
- Warnings: **6**
- Passed checks: **445**

## Failed or replaced schemes

- `INF179KC1CB9` — hard check failed; no previous month available, row dropped

## Levels

- `weight_sum`: hard (80.0..105.0 pct of NAV)
- `isin_format`: hard (^[A-Z]{2}[A-Z0-9]{9}[0-9]$)
- `duplicate_isin`: hard_unless_aggregated (aggregated by sum before validation)
- `contract_holdings`: hard (fundface.contract.validate_dataset('holdings'))
- `positive_weight`: hard (0 < weight_pct <= 100)
- `row_drift`: warn (+/-30% vs previous month)
- `coverage_holdings`: warn
- `coverage_ter`: warn
- `coverage_nav`: warn
- `coverage_benchmark`: hard
