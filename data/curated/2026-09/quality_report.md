# Quality report — 2026-09

Run `2026-09-20261125T193022Z-1743f8` at 2026-11-25T19:52:59+00:00.

- Hard failures: **0**
- Warnings: **153**
- Passed checks: **12**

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
