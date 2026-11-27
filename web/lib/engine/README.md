# Browser-safe engine (TS port)

This folder is a faithful, dependency-free port of `src/fundface/engine`. It is
pure TypeScript ES modules: no Node APIs, no DOM, no pydantic/pandas, no npm
dependencies, no file IO, no caches and no mutable module state. Import from
`./index` (or `@/lib/engine`).

Public entry point: `analyze(portfolio, reference) -> Result`. A `ReferenceData`
provider **must** be supplied — the Python `get_reference()` loader and the
`fundface.contract` import are deliberately absent. `createContractReference(bundle)`
builds a provider from plain, already-loaded contract rows.

## Module map

| Python source | TS file | Notes |
|---|---|---|
| `models.py` | `models.ts` | Plain interfaces + `cashflow`, `netInvested`, `totalValue`, `mappedSchemes`. Dates are ISO `YYYY-MM-DD` strings, not `datetime.date`. |
| `xirr.py` | `xirr.ts` | `npv`, `xirr`, `xirrNewton`, `withTerminalValue`, `xirrOk`. Grid bracketing + bisection is the primary solver; Newton only cross-checks. No rate without a sign change. Reason/note strings verbatim. |
| `overlap.py` | `overlap.ts` | `pairwiseOverlap`, `aggregateExposure`, `overlapAnalytics`. Weights are fractions; foreign holdings included. |
| `fees.py` | `fees.ts` | `feeDrag`. Absolute value-weighted **Total** TER of the held plan; benchmark TER is optional analytics only. |
| `concentration.py` | `concentration.ts` | `concentration`. Sector buckets from `industry`, foreign exposure reported separately, HHI. |
| `discipline.py` | `discipline.ts` | `sipDiscipline`. Continuity 60% / regularity 40%; population stddev of SIP gaps. |
| `volatility.py` | `volatility.ts` | `portfolioVolatility`. Current basket at constant weights over a trailing daily-NAV window. RSK warning strings preserved. |
| `benchmark.py` | `benchmark.ts` | `navOnOrBefore`, `replayBenchmark`, `benchmarkRate`. Negative unit balances allowed (documented simplification). |
| `scoring.py` | `scoring.ts` | `WEIGHTS`, `scoreStats`, `archetype`, `benchmarkExcess`. Six 1..99 stats, renormalised weights, tier thresholds. |
| `analyze.py` | `analyze.ts` | `SCHEMA_VERSION = "1.1"`, `STAT_LABELS`, `analyze`. Zero-value override, composition tag, ordered warnings. |
| `reference.py` | `reference.ts` | `ReferenceData` protocol as an interface, plus `toReferenceData` for camelCase providers. **No loader.** |
| `contract_adapter.py` | `adapter.ts` | `percentToFraction`, `titleCase`, `cleanText`, `contractToHolding`, `terFraction`, `createContractReference`. Percent→fraction, lower-case enums→title case. No pandas, no loaders. |
| `ingest.py` (partial) | `merge.ts` | `mergeDuplicateSchemes` mirrors `_merge_duplicates` so repeated CAS folios collapse before overlap. The rest of ingest/PDF parsing is out of scope here. |
| — | `result.ts` | UI-compatible `Result` type; see shape notes below. |
| — | `dates.ts`, `pycompat.ts` | Pure ISO-date arithmetic and Python `round`/`str`/`%` compatibility helpers. |

## Unit / key traps honoured

- `weight_pct` and all TER values are **percent** in the contract bundle;
  `adapter.percentToFraction` divides by 100 before anything analytical runs.
  Engine holdings/TER are fractions in 0..1. No synthetic cash row is created.
- XIRR uses the fixed grid + bisection, with Newton only as a cross-check;
  `reason` strings are returned, not thrown, and a missing sign change yields
  `rate: null`.
- FEE is scored from absolute value-weighted `total_ter_pct` of the held plan,
  never `base_ter_pct`. Benchmark TER only populates optional analytics.
- A zero-value portfolio gets all-null stats, overall 0 / bronze, archetype
  `"No Open Holdings"`, and the two documented strings in warnings/data needs.
- Unmapped schemes are copied into `Result.unmapped_schemes`, never dropped.
- `RSK` is current-basket constant-weight volatility; the `STAT_LABELS.RSK`
  string and the volatility warning text are unchanged.

## Deliberate divergences / items to verify against the Python oracle

1. **Dates** are ISO strings. `daysBetween`/`addDays` use UTC calendar arithmetic,
   so results match `datetime.date` for whole days and are timezone-independent.
2. **`Result` normalisation for the UI**: `web/lib/types.ts` requires strings for
   stock `name`/`industry` and fee-row `plan`/`ter`. Python allows `null` there.
   The engine keeps nulls internally and `analyze` maps `null -> ""` for names,
   plans and industries, and `null TER -> 0` with an extra `ter_missing: true`
   flag. All other analytics fields (pairs, notes, totals) are preserved as-is.
3. **`statistics.fmean` / `pstdev`** are implemented with plain float sums.
   CPython uses exact rationals internally; differences are at the last few
   bits and should not change any score, but a bit-exact parity test may see them.
4. **`round()`** is mirrored as ties-to-even (`pyRound`). CPython's decimal
   correction for pathological floats is not reproduced; normal score inputs are
   unaffected.
5. **`str.title()`** is mirrored for ASCII letters only; non-ASCII fund names may
   case differently.
6. **`createContractReference`** assumes the caller has already selected the
   month (Python's adapter takes a `month` argument and the loaders filter).
   `latest_nav` picks the maximum-date row per scheme; pandas' `tail(1)` on a
   non-stable sort could pick a different row if duplicate dates exist.
7. **`xirrNewton`** returns the `"Newton: flows are degenerate."` reason for an
   empty flow list, where Python raises. The primary `xirr` never raises, as in
   Python.
8. **`privacy.py` is not ported.** Use the existing `web/lib/pii.ts` (`safeResult`)
   before rendering; it already mirrors the engine's mobile-number rule.
9. **`ingest.py` is not ported** apart from the folio-merge helper. Whoever builds
   the PDF-to-Portfolio half of v2 must produce the `Portfolio` shape defined in
   `models.ts` (public identifiers only, dated transactions with ISO dates).
10. No module-level caches: every provider method re-filters its rows. Results
    are identical run-to-run; performance is O(rows) per query.
11. Warning/data-need strings are copied verbatim from Python; if a parity test
    compares them, any mismatch is a porting bug rather than an intended change.
