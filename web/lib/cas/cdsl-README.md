# `cdsl.ts` — browser CDSL / NSDL holdings parser

Port of `casparser/parsers/cdsl.py` (dedicated CDSL parser, ~838 lines) to a
pure TypeScript function:

```ts
parseCdsl(linesByPage: Line[][], fileType: "CDSL" | "NSDL", debug?: CdslDebug): CdslCASData
```

`Line` comes from `./lines` (pdf.js text items → baseline-clustered positioned
lines). No file IO, no DOM/Node APIs, no npm dependencies added. All numeric
values are plain `number`; dates are ISO `YYYY-MM-DD`.

The returned shape is deliberately snake_case to match `casparser.types` JSON
and, critically, `portfolioFromCdslCas` in `web/lib/ingest/cdsl.ts`:

```
{ accounts: [ { name, type, folios, balance,
                equities, mutual_funds, bonds } ],
  statement_period: { from, to }, file_type, parse_warnings }
```

The ingest reducer reads only `accounts[].mutual_funds[].{name, isin, amfi,
balance, nav}` (plus equity/bond **counts** for its out-of-scope warnings).

## Privacy

No investor name, PAN, email, phone, address, `dp_id`, `client_id`, UCC, folio
number, folio holder or PRAN is extracted or returned. DP/Client ids are parsed
only into an in-memory account key (`${type}|${dp}|${client}`) so a section
header can find its roster account, then discarded. A wrapped folio tail is
consumed internally only to locate the numeric columns correctly; the value is
discarded. The optional `debug` argument carries **counts only** (`skipped`
reason → integer); no CAS text is logged or returned.

## Python functions ported

| Python (`cdsl.py`) | TypeScript |
|---|---|
| `parse_cdsl` (entry point) | `parseCdsl` |
| `_find_period` | `findPeriod` (+ `periodDate`) |
| `_to_decimal`, `_opt_decimal`, `_looks_numeric`, `_rel_close` | `toDec`, `optDec`, `looksNumeric`, `relClose` |
| `_full_type`, `_account_key`, `_split_bo_id` | `newAccount`, `accountKey`, `splitBoId` |
| `_is_summary_demat_row`, `_is_summary_mf_folios_row` | `isSummaryDematRow`, `isSummaryMfFoliosRow` |
| `_account_from_summary_row`, `_mf_folios_account_from_summary` | `accountFromSummaryRow`, `mfFoliosAccountFromSummary` (owners/PII dropped) |
| `_is_holdings_header`, `_is_total_row` | `isHoldingsHeader`, `isTotalRow` |
| `_parse_holdings_row` | `parseHoldingsRow` |
| `_parse_mf_holdings_row` | `parseMfHoldingsRow` (folio consumed for column math, emitted as `null`) |
| `_resolve_cdsl_mf_pnl_returns` | `resolvePnlReturns` |
| `pageobj.blocks_from_atoms` + `_column_cluster` + `_join_column_atoms` | `blocksFromLines`, `columnCluster`, `joinColumnAtoms`, `cellsFromAtoms`, `lineAtoms` |

The relevant regexes are transliterated from the Python module constants (ISIN,
numeric, folio-tail, period, DEMAT type, DP/Client/BO ID). The 13-cell / 7-cell
MF row templates, the wrapped-folio tail splice, the distribution-mode
discriminator and the P&L/return identity resolution are preserved.

## Deliberate divergences / gaps

- **Block reconstruction (highest-risk).** Python consumes pdfium *text-show
  atoms* via `pageobj.extract_atoms`; the browser only receives `Line[]` from
  `lines.ts`. Atoms are approximated as gap-delimited char runs on each line,
  then clustered with the same tolerances (`Y_BLOCK_TOL=9`, `X_LEFT_TOL=3`,
  vertical strip gap 9, centre-drift 1, left-edge cutoff 100). Baseline is used
  in place of `y_top` (constant ascent makes gaps equivalent). Cell counts and
  positional row parsing depend on this approximation — **needs oracle parity
  testing on real CDSL PDFs**.
- **No demat equity / bond modelling beyond counts.** Non-INF equity rows are
  parsed into `CdslAccount.equities` only so `portfolioFromCdslCas` can emit its
  "N demat equity position(s) ignored" warning; they are never mixed into
  holdings. `bonds` is always `[]` — the Python dedicated CDSL parser never
  constructs `Bond` rows either. INF-ISIN ETF rows from the equity table *are*
  routed into `mutual_funds`, matching Python's PROD-compatibility rule.
- **Scheme-code → UCC descriptive-block scan (Python Phase 2) not ported.**
  UCC is an investor client code; `portfolioFromCdslCas` does not read it. The
  `ucc` and `folio` fields exist in the returned MF objects for shape parity
  with `casparser.types.MutualFund` but are always `null`.
- **NPS section not ported.** `_parse_nps`, `_build_nps_scheme`,
  `_is_nps_holding_block`, `_norm_tier` and all `NPS_*` helpers are omitted.
  NPS rows carry a PRAN (personal account identifier) and `portfolioFromCdslCas`
  does not consume `nps`, so parsing them would add PII surface with no engine
  benefit. No `nps` field is emitted.
- **`investor_info` not ported** — privacy rule; the field does not exist here.
- **`amfi` is always `null`.** `casparser_isin` is a native database unavailable
  in-browser; the engine's `plan_isins` resolves schemes by ISIN then aliases.
- **Dates normalised to ISO.** Python stores the printed `dd-Mon-yyyy` /
  `dd/mm/yyyy` period string verbatim; this port converts to `YYYY-MM-DD`.
- **Numbers, not `Decimal`.** Last-bit float rounding may differ from Python
  for large `value` / P&L figures. P&L relative tolerance is 0.005, matching
  `_rel_close`.
- **No fallback MF account.** If the page-2 "Mutual Fund Folios" summary row is
  not reconstructed, the "MUTUAL FUND UNITS HELD AS ON" table has no target
  account and its rows are skipped — same behaviour as Python (`cur_account =
  None`). Watch the `no_account_or_mode` debug counter.

## Needs oracle verification

1. Page-2 roster row cell counts (must be 4) and BO-ID ↔ account key matching
   on a real CDSL CAS.
2. MF holdings row numeric column assignment — all three Python templates
   (13-cell with ARN/DIRECT, 7-cell, reduced 7-cell), especially rows where the
   NAV/units columns are centre-aligned or a long folio wraps.
3. `resolvePnlReturns` against a statement that prints both profit and return%
   versus one that prints only return%.
4. INF-ISIN ETF routing from the equity holdings table.
5. `periodDate` for both `dd-Mon-yyyy` and numeric `dd/mm/yyyy` period strings.
6. Confirm that withholding `ucc`/`folio` has no effect on any downstream
   consumer (the current `portfolioFromCdslCas` reads neither).
