# Browser-safe CAS reducer (TS port)

Faithful, dependency-free port of the **reducer** half of
`src/fundface/engine/ingest.py`. The v2 browser layer parses the CAS PDF and
hands the resulting plain object to `casDataToPortfolio`; this folder never
opens a PDF, touches the filesystem, imports pydantic, or reads a Node/DOM API.

Public entry point:

```ts
import { casDataToPortfolio } from "@/lib/ingest";

const portfolio = casDataToPortfolio(casData, reference, {
  valuationDate: "2026-10-31", // optional; defaults to latest txn date, then today
});
```

`reference` is the existing `ReferenceData` interface from
`@/lib/engine/reference` — no loader is provided in the browser. `casData` may
be a plain object or a pydantic-like object exposing `model_dump()`/`dict()`.

## Module map

| Python (`engine/ingest.py`) | TS file / export | Notes |
|---|---|---|
| `_as_dict` | `core.asRecord` | Plain object or `model_dump()`/`dict()`; arrays/scalars throw. |
| `_parse_date` | `core.parseDate` | All five `strptime` formats, in Python's order. Returns ISO date strings. |
| `_norm` | `core.normalizeName` | `re.sub(r"[^a-z0-9]+", " ", lower()).strip()`. |
| `_TXN_RULES`, `_NON_INVESTMENT_TOKENS` | `core` (internal) | Rule order and needles unchanged, including the two unreachable needles. |
| `_is_investment_txn` | `core.isInvestmentTxn` | Excludes tax/tds/stt/stamp/segregation/reversal/misc/unknown. |
| `_txn_kind` | `core.txnKind` | Dividend/bonus precedence; numeric-default `purchase`. |
| `_txn_label` | `core.txnLabel` | type → description → narration, Python `or` semantics. |
| `_to_transaction` | `core.toTransaction` | `abs(units)`/`abs(amount)`, price/unit_balance kept signed. |
| `_iter_schemes` | `cas.iterSchemes` | Walks `data -> folios -> schemes`; all folio metadata ignored. |
| `_merge_duplicates` | **not reimplemented** — `engine/merge.mergeDuplicateSchemes` | Imported as-is. |
| `_SchemeMapper` | `core.SchemeMapper` | ISIN-first, AMFI next (CDSL only), alias last; first entry wins. |
| `_closing_units` | `core.closingUnits` | Stated close → last balance → signed tape sum, then `abs`. |
| `_build_scheme` | `cas.buildScheme` (internal) | NAV warning + unmapped report strings verbatim. |
| `portfolio_from_cas` | `cas.casDataToPortfolio`, `cas.portfolioFromCas` | Primary v2 path; `source: "cas"`. |
| `portfolio_from_cdsl_cas` | `cdsl.portfolioFromCdslCas` | Bonus port; `source: "cdsl"`. |
| `portfolio_from_manual` | `manual.portfolioFromManual` | Bonus port; `source: "manual"`. |
| — | `types.ts` | Permissive shapes for parsed CAS rows and ingest options. |
| — | `selfcheck.ts` | Dependency-free assertions; not imported by `index.ts`. |

`pyTruthy`, `firstTruthy`, `pyFloat`, `hasOwn`, `lookupNav`, `optionalText`,
`asArrayOrSingleton` and `valuationDateISO` in `core.ts` are small Python-semantics
helpers with no Python counterpart by name.

## Behaviour preserved deliberately

- ISIN-first mapping, then name alias; AMFI code first only for CDSL rows.
- `plan_isins` duplicates resolve to the **first** entry (`setdefault`).
- Tax / segregation / reversal / misc / unknown transaction rows are dropped.
- Dividend re-invest detection and bonus → `DIVIDEND_REINVEST`; `"switch-out"`
  and `"re-invest"` needles are effectively unreachable after Python's
  `-`/`_` → space replacement — kept that way, not "fixed".
- Closing units: explicit close field, else last transaction balance, else the
  signed tape sum; `abs()` applied in all cases.
- One `reference.latest_nav(...)` call for all mapped ids; `nav === null` yields
  a warning and a zero value, never a synthetic NAV.
- Unmapped schemes are returned in `unmapped_schemes`, never dropped.
- Repeated folios of one scheme collapse through `mergeDuplicateSchemes`.
- Warning strings are copied verbatim, including the CDSL RET/DSC data-need note.
- **Privacy:** only scheme name/ISIN/plan/option, dated transaction type, units,
  price, amount and balances are read. Investor name, PAN, email, phone, address,
  folio number, advisor and nominee fields are never copied into `Portfolio`.

## Deliberate divergences / gaps to verify against the Python oracle

1. **Dates are ISO strings**, as in the rest of the engine port. `parseDate`
   accepts exactly Python's five formats; `%Y` is enforced to 4 digits and `%b`
   to case-insensitive English three-letter abbreviations. Invalid calendar
   dates raise `Unrecognised transaction date: '<text>'` (same wording as Python).
2. `Date` objects are accepted by `parseDate` and `valuationDate` and converted
   with **UTC** fields so results are machine-independent. `todayISO()` uses
   **local** fields, matching Python's `date.today()`. This is the only clock read.
3. Python truthiness is emulated by `pyTruthy`; empty plain objects are treated
   as truthy (like pydantic models), whereas an empty Python `dict` is falsy.
   No CAS field relies on that distinction.
4. `pyFloat` mirrors `float()` for ordinary numbers and numeric strings, and
   tolerates underscores / `inf` / `nan`. Invalid numeric strings throw.
5. Python `str()` on a nested dict gives a dict repr; TS `String()` gives
   `[object Object]`. Only observable if casparser returns a dict where a
   scheme name or transaction type string is expected.
6. casparser **statement period** and **parse warnings** are accepted by the
   input type but ignored, exactly as `portfolio_from_cas` ignores them. They do
   not seed the valuation date or `Portfolio.warnings`.
7. `data`/`folios`/`schemes`/`accounts`/`mutual_funds` may be a single object or
   an array; Python wraps Mappings too. Non-object scalars yield no rows here,
   where Python would iterate characters and then fail in `_as_dict`.
8. CDSL `ignored_equities` / `ignored_bonds` count rows for arrays and treat a
   single object as one row; Python's `len()` on a dict would count its keys.
9. Manual-entry `price == 0` throws `Error("float division by zero")` rather
   than Python's `ZeroDivisionError`. Manual `purchases` with a missing `date`
   raise the same `Unrecognised transaction date: 'undefined'`-style error.
10. No PDF parsing, no pydantic dependency, no contract loader, no module state.
    The caller supplies a `ReferenceData` provider and pre-parsed CAS object.
11. `casDataToPortfolio` adds an options object (valuation date + a snake_case
    spelling) that has no exact Python equivalent beyond the `valuation_date`
    keyword argument.

`selfcheck.ts` exercises the date formats, txn-kind/exclusion rules, mapping,
valuation and warning strings without any test framework. It is not exported
from `index.ts` and is safe to drop from a production bundle.
