# Quality report — 2026-10

Run `2026-10-20261125T195314Z-88de2c` at 2026-11-25T19:54:39+00:00.

- Hard failures: **0**
- Warnings: **1**
- Passed checks: **468**

## Failed or replaced schemes

- none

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
- `nav_cadence`: hard (>=200 distinct NAV dates and median gap <=7 days in trailing 365 days)
