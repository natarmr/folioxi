# Browser CAS parser (`web/lib/cas`)

This folder is the v2 replacement for POSTing a CAS to `/api/analyze`. It reads
the PDF with `pdf.js`, reconstructs positioned lines, and applies the CAMS /
KFintech DETAILED table rules. **No PDF bytes, password or investor identity
leave the browser; nothing is written to storage.**

| File | Python original |
|---|---|
| `lines.ts` | `casparser/parsers/extract.py` — atom overlay dedup, baseline clustering, gap-based line text |
| `cams.ts` | `casparser/parsers/cams_detailed.py` — column detection, cell assignment, folio/scheme/transaction parse loop, balance checks |
| `classify.ts` | `casparser/parsers/_classify.py` — transaction type, dividend rate, scheme-name cleanup, decimal/date parsing |
| `types.ts` | Reduced `casparser/types.py` shape — **investor/folio-holder/PAN fields deliberately absent** |
| `index.ts` | `casparser.read_cas_pdf` dispatcher, browser-only (`pdfjs-dist`) |

## Deliberate divergences

- `casparser_isin` is a bundled native database and cannot run in the browser.
  `Scheme.isin` is taken from the printed `ISIN:` header; `amfi` is left null.
  The engine's `plan_isins` reference resolves schemes by ISIN then aliases,
  so no investor-visible data is lost.
- The investor block is never extracted (`investor_info` does not exist here).
  Folio numbers and holder names are used only as in-memory parse boundaries.
- Dates are ISO `YYYY-MM-DD` strings; amounts are plain numbers rather than
  `Decimal`. Ongoing float rounding may differ in the last bit from casparser.
- Only CAMS / KFintech **DETAILED** statements are supported in this first port.
  NSDL / CDSL holdings-only and CAMS SUMMARY remain to be ported.
- Float tolerance for balance checks is 0.005, matching casparser.

## Needed before release

- Field-by-field `Result` parity against the Python oracle on `CAMS_CAS.pdf`.
- Port CDSL/NSDL and CAMS SUMMARY, or state the limitation on the intake page.
- Verify the browser PII guard still refuses any render with PAN/email/mobile.
