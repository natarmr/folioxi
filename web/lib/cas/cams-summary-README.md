# `cams-summary.ts` — browser CAMS / KFintech SUMMARY parser

Pure TypeScript port of `casparser/parsers/cams_summary.py` (~18 KB, column-based
SUMMARY CAS reader). Entry point:

```ts
parseCamsSummary(
  linesByPage: Line[][],
  fileType: "CAMS" | "KFINTECH",
  debug?: { skipped: Record<string, number> },
): CASData
```

`Line` comes from `./lines` (pdf.js text items → baseline-clustered positioned
lines). The returned object is the same reduced, PII-free `CASData` shape used
by `parseCamsDetailed` (`./types.ts`): `folios[].schemes[]` with `isin`, `name`
(`scheme`), `open` / `close` / `closeCalculated`, `valuation`, and `transactions`.
`casType` is `"SUMMARY"`. No file IO, no DOM/Node APIs, no dependencies added,
no raw CAS text logged or returned.

**Not wired into `index.ts`** — that file is owned by a parallel workstream.
Import directly from `./cams-summary` until the dispatcher is updated.

## Privacy

No investor name, PAN, email, phone, address, folio holder or advisor field is
extracted or returned. A folio number is used only as an in-memory `Map` key to
group schemes and is emitted in the `folio` field (the same public shape
`cams.ts` already produces; the ingest reducer ignores it). Scheme names are
public fund identifiers. The optional `debug` argument carries **counts only**
(key → integer); no CAS text or shape snippets are stored there.

## Python functions ported

| Python (`cams_summary.py` / imported) | TypeScript |
|---|---|
| `parse` (entry point) | `parseCamsSummary` |
| `detect_summary_columns` | `detectSummaryColumns` |
| `_words_on_line` (SUMMARY variant: x-gap **or** literal whitespace) | `wordsOnSummaryLine` |
| `_build_summary_columns` + `COLUMN_RULES` / `SUMMARY_HEADER_LABELS` | `buildSummaryColumns`, `COLUMN_RULES`, `SUMMARY_HEADER_LABELS` |
| `_summary_column_ranges` | `summaryColumnRanges` |
| `assign_summary_cells` | `assignSummaryCells` |
| `_decimal`, `dateutil.parse` on NAV dates | `toDecimal`, `casDate` / `navDateIso` from `./classify` |
| `AMC_RE`, `FOLIO_CELL_RE`, `ISIN_CELL_RE`, `SUMMARY_DATE_RE`, `SCHEME_CELL_RE`, `SCHEME_LOOKS_LIKE_DATA`, `SUMMARY_TOTAL_RE` | same-named local regex constants (verbatim patterns) |

Constants preserved: `SUMMARY_MIN_HITS=5`, `HEADER_WINDOW_Y=15`, `XCLUSTER_GAP=7`,
`NUMERIC_WIDTH=42`, all column anchor rules and priority ordering, the
scheme-looking-like-data gate, and the "all other cells empty" continuation
gate. `investor_info` is intentionally absent.

## Deliberate divergences / gaps

- **`isin_search` not ported.** The browser has no `casparser_isin` database.
  Python calls `isin_search(name, rta, code, isin=isin)` to resolve/correct the
  ISIN, AMFI code and scheme type; here the printed ISIN is kept verbatim,
  `amfi` is `null` and `type` is `"N/A"`. Same divergence as `cams.ts` — the
  engine resolves schemes through `plan_isins` and aliases.
- **No investor block** (`extract_cams_kfin_investor` skipped) — privacy rule.
- **Dates are ISO `YYYY-MM-DD`.** Python stores the printed `01-Jan-2015` in
  `statement_period` and converts NAV dates with `dateutil`. Here both are ISO;
  a missing/unparseable NAV date falls back to the statement date, then
  `1970-01-01`, matching Python's fallback.
- **Numbers are plain `number`, not `Decimal`.** Last-bit rounding may differ
  for large market values.
- **Local `_words_on_line`.** `lines.ts`'s exported `wordsOnLine` assigns the
  same x-range to every token split out of one whitespace-containing run,
  which would distort this parser's 7pt x-clustering of KFin's multi-word
  headers. A faithful local implementation keeps per-token x bounds. Its
  `flatMap` call uses an explicit lambda: `flatMap(wordsOnSummaryLine)` would
  pass the array index as the `minGap` argument and split every character.
- **Folio numbers are not a composite key.** Python keys `folios` by folio
  number alone; this port does the same (`cams.ts` keys by AMC + folio). A
  folio number repeated under two AMC headers would collide — same as Python.
- **`parseWarnings` is always empty.** The Python SUMMARY parser emits no
  warnings; the field exists only for shape parity with `parseCamsDetailed`.
- **pdf.js chars vs PDFium atoms.** `lines.ts` synthesises per-character
  positions from pdf.js text items; header x-clustering and cell-zone
  assignment depend on those coordinates and can differ from the Python
  original on some templates.

## Needs oracle verification

1. Header detection on real KFin SUMMARY PDFs, where "Cost Value | Closing
   Unit Balance | Price | Market Value" and "Folio No. | ISIN | Scheme Name |
   NAV Date" span 2–3 baselines — confirm the 15pt window and 7pt x-clusters
   produce all 8 canonical columns in the right order.
2. `NUMERIC_WIDTH=42` zone boundaries for large cost / market values and for
   NAV dates that extend left of the `NAV Date` label.
3. Folio `/0` overflow recovery and ISIN regex fallback when a long folio
   bleeds into the ISIN cell.
4. Scheme-name continuation fragments vs the trailing `Total` / `Grand Total`
   row and the vertical watermark — confirm no disclaimer text is appended to
   the last scheme name.
5. `SCHEME_CELL_RE` / `SCHEME_LOOKS_LIKE_DATA` against real RTA-code prefixes
   (`D110-`, `117 IOD1G-`, `PP001ZG-`) and wrapped long names.
6. `valuation` (NAV, cost, market value, date) and `close` units against the
   Python oracle's JSON for the same SUMMARY PDF before enabling this parser
   in the intake dispatcher.
7. `statementPeriod.from == to` on a statement whose `as on` date appears only
   once, on a wrapped or rotated line.
