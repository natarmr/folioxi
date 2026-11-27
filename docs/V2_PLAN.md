# v2 plan — website-only, PDF in / card + report out

Status: **scope locked 2026-11-26, work in progress.** This is the plan for the
next product release. `docs/SCOPE.md` records the scope; `docs/DECISIONS.md`
records the choices and what was rejected. Contract changes for v2 are additive
1.x only and are **proposed, not applied** in `docs/V2_CONTRACT_PROPOSALS.md`.

## Definition of v2

A visitor opens a static website, picks a CAS PDF, types its password in the
page, and gets a six-stat card plus a report. Parsing and scoring happen in the
browser. Nothing is uploaded, nothing is stored, there is no account and no
login. The Python engine and CAS scripts stay in the repo as a **development
oracle** for parity tests; they are not part of the website.

## Locked decisions (2026-11-26)

1. **Additive 1.x contract only.** No 2.0: no removed/renamed columns, no unit
   or key change, no tightened nullability. New enum values, new datasets and
   new rows are allowed. Proposals need contract-owner sign-off before they are
   applied to `src/fundface/contract/`, `docs/CONTRACT*.md` or fixtures.
2. **No accounts, no auth, no persistence anywhere.** No server-side or
   browser-side storage (`localStorage`, `sessionStorage`, IndexedDB, cookies,
   service-worker caches). No saved cards, no history, no login. A user-triggered
   download of the generated card/report is an output, not app state.
3. **Website-only; in-browser parsing is mandatory.** No repo download, no
   installed companion, no `/api/analyze`, no POST of a PDF. If in-browser
   parity cannot be reached, the v2 premise fails — there is no fallback path.

## Scope

**In:** in-browser CAS parsing (CAMS dated transactions and CDSL/NSDL
holdings-only); in-browser port of the six-stat engine producing the same
`Result` as the Python oracle; card + report rendered client-side with the PII
guard; shareable card image; additive coverage (more AMCs prioritised by real
CAS frequency, debt/hybrid and demat as new additive datasets); percentiles
computed against a shipped static cohort distribution (never live user data);
static methodology/SEO pages; full test suite including a browser network
harness.

**Out:** accounts, auth, any persistence, any server-side CAS handling, the
FastAPI endpoint and the Next.js `/api/analyze` route in the product, hosted
storage, buy/sell advice, fuzzy auto-matches, synthetic holdings for NAV-only
products, proxy/IP evasion, the GPL/AGPL `mupdf` extra.

## Architecture (target)

```
CAS PDF + password (in browser memory only)
  -> pdf.js text extraction -> TS CAS parser (CAMS / CDSL / NSDL rules)
  -> Portfolio (public identifiers + dated money movements only)
  -> TS engine (port of src/fundface/engine/*)
  -> Result (PII-scanned) -> card + report + optional image download

Static host: same-origin GETs only (app bundle, fonts, public reference JSON).
No POST, no cookies, no storage, no telemetry. CSP connect-src 'self'.
```

The reference data shipped to the browser is a **build artifact** exported from
the frozen contract datasets (public data only). It does not change the contract.

## Phases and gates

### Phase 0 — scope and proposals (this document)
_Done when:_ scope/decisions recorded, contract proposals written, owner has
approved the additive entries.

### Phase 1 — browser-only spike (critical path)
- Port the CAS parse rules to TypeScript with `pdf.js`; port the pure engine
  functions (`xirr`, `scoring`, `overlap`, `fees`, `concentration`,
  `discipline`, `volatility`, `benchmark`, `analyze`, `models`).
- Export compact same-origin reference JSON from the curated contract data.
- Delete `web/app/api/analyze/route.ts`; remove the PDF upload/POST path from
  `web/app/page.tsx`; add password-in-page handling held only in memory.
- Mirror `find_pii()` in TS with the identical `[6-9]\d{9}` mobile rule; add CSP.
- Add a Playwright harness that fails on any POST or any request carrying PDF
  bytes, a password or holding data.

_Gate:_ one real CAMS statement (dated transactions) and one CDSL/NSDL
holdings-only statement parse entirely in the browser; every `Result` field
matches the Python oracle; network harness green; zero persistence APIs used.

### Phase 2 — card and report in the browser
- Rewire `PlayerCard` / `ReportView` to consume the in-browser `Result`.
- Card image export, warnings, data needs, unmapped schemes, the "descriptive
  not advice" statement and the RSK caveat.
- Static methodology / SEO pages built from public data.

_Gate:_ rendered card matches the Python-produced card for the same CAS; PII
tests pass.

### Phase 3 — additive coverage
- Approve and apply the entries in `docs/V2_CONTRACT_PROPOSALS.md`.
- Add parsers for the next AMCs, ranked by frequency in real CAS rather than a
  blind global top-150; add `debt_holdings` and `demat_holdings` datasets.
- Curate a second usable month; keep fuzzy suggestions manual and unmapped
  schemes reported, never dropped.

_Gate:_ ≥90% join coverage on the target CAS set; 0 hard failures;
`validate_dataset` green for every month.

### Phase 4 — polish and release
- Percentiles from the shipped cohort distribution (no user data involved).
- Update `README.md`, `DEPLOYMENT.md`, `ENGINE.md` / `SCORING.md`, regenerate
  `docs/result.schema.json`, devlog, full suite + real-data E2E, release tag.

## Phase 1 spike result (27 Nov 2026)

**Verdict: in-browser text extraction is feasible.** `pdfjs-dist@6.5.438`
works under Node 24 and in the browser; the dev-only scripts
`scripts/spike_extract_lines.py` (casparser/PDFium) and
`web/scripts/spike-extract.mjs` (pdf.js) compare aggregate extraction metrics
without printing any PDF text or password.

On the real `cas_inbox/CAMS_CAS.pdf` (3 pages, 4 folios, 7 schemes, 21
transactions — the same statement used in the devlog):

| Metric | casparser / PDFium | pdf.js + baseline clustering |
|---|---:|---:|
| lines | 132 | 143 |
| lines with a date | 33 | 33 |
| lines with an amount | 30 | 30 |
| lines with an ISIN | 7 | 7 |
| fingerprint (normalised line hashes) | `11e93a76324a` | `134c69edd6c4` |

Date/amount/ISIN counts match exactly; the line count differs slightly because
of header-window and overlay grouping. That is a parser-porting problem, not a
text-extraction blocker.

One caution: `cas_inbox/AUG2026_AA97460076_TXN.pdf` is **not** a usable oracle —
casparser's `extract_pages` returns 7 lines / 77 chars for it and `read_cas_pdf`
raises `AttributeError`, while pdf.js extracts ~24k characters over 8 pages.
Do not treat that file as a parity target; use `CAMS_CAS.pdf`.

Still to prove: port `cams_detailed.py`'s column detection and scheme/region
heuristics to TS, then compare the parsed `Result` field-by-field against the
Python oracle. Adding `pdfjs-dist` also surfaced 3 npm audit findings (2 high,
1 critical) in the existing dependency tree — review before release.

## Phase 1 progress (continued, 27 Nov 2026)

Three more pieces are in the workspace, all under `web/lib/` and all
verified with `npm run typecheck`:

- `web/lib/engine/` — TypeScript port of the pure engine functions
  (`analyze`, `xirr`, `scoring`, `overlap`, `fees`, `concentration`,
  `discipline`, `volatility`, `benchmark`, contract adapter). The port's own
  self-check passes and a synthetic 2-fund case matched the Python oracle
  field-for-field, including all six stats, archetype and warning strings.
- `web/lib/ingest/` — TypeScript port of `engine/ingest.py`
  (`casDataToPortfolio`), with a 59-assertion dependency-free self-check and
  no investor/PAN/folio fields in the output.
- `web/lib/cas/` — browser CAMS/KFintech DETAILED reader on `pdf.js`. Two
  narrow line-merge heuristics were needed because pdf.js splits ~11 table
  rows that PDFium keeps whole; a wider global y-tolerance was rejected
  because it turns "NAV on ..." footers into fake transactions.

On `cas_inbox/CAMS_CAS.pdf` the browser CAMS reader now produces exactly the
oracle's structure: **4 folios, 7 schemes, all 7 full ISINs, 21 transactions**,
with identical per-scheme transaction counts and type sequences
(`[2,2,5,4,2,2,4]`). Remaining differences: 4 parse warnings vs the oracle's
0 (unit-balance reconciliation), so the parser is close but not yet
byte-for-byte identical.

**Gate not yet passed:** no field-by-field `Result` comparison yet, because
the static reference-data export from curated Parquet to same-origin JSON is
not built. No UI work has started.

## Phase 1/2 status (end of 27 Nov 2026 session)

**Card-level parity gate: passed.** With the static reference bundle exported
by `scripts/export_web_reference.py` (15.3 MB, 79,475 NAV rows), the full
browser path — pdf.js → `web/lib/cas` → `web/lib/ingest` → `web/lib/engine` —
produces the same card as the Python oracle on `CAMS_CAS.pdf`:

| Field | Python oracle | Browser |
|---|---|---|
| DIV / RET / FEE / CON / DSC / RSK | 90 / 99 / 97 / 84 / 8 / 48 | 90 / 99 / 97 / 84 / 8 / 48 |
| overall / tier / archetype | 71 / gold / The Mixed Bag | 71 / gold / The Mixed Bag |
| n_schemes / warnings / data needs | 7 / 2 / 0 | 7 / 2 / 0 |
| per-scheme units and values | exact | exact |

Two parser fixes were needed: a closing-unit-balance fallback from the last
printed running balance (pdf.js misses that footer atom on six templates), and
a narrow bare-date/text-only row merge. Both are documented in
`web/lib/cas/README.md`.

**XIRR difference fixed:** a narrow date-layer correction now uses an unused
bare-date line on the same page for a redemption whose date repeats the
preceding purchase. The browser now matches the oracle exactly on XIRR
(`-0.10193478912115098`) and excess return (`0.10804359018802637`), in addition
to every card field.

**Reference bundle compacted:** `scripts/export_web_reference.py` now writes a
columnar `latest.json` (7.8 MB, down from 15.3 MB), expanded client-side by
`web/lib/reference.ts`. `web/scripts/check-privacy.cjs` now rejects any server POST in the product
source except the separate workstream's dev-only `/export/*` download routes
(which the intake page never calls). Next.js was upgraded to
16.4.6; `npm audit` reports 0 vulnerabilities.

**Server path removed:** `web/app/api/analyze/route.ts` is deleted; the intake
page parses in-browser and fetches only `/reference/latest.json` and
`/pdf.worker.min.mjs`. `npm run build` emits static routes only. CSP restricts
`connect-src` to `'self'`, and `npm run check:privacy` fails on any POST path,
persistence API, cookie or beacon in the product source.

**Real browser network trace: done.** With a decrypted copy of the test CAS
(no real password used), a Brave tab was instrumented before upload. The
successful parse (1.1 s, 7 funds, 21 transactions) produced only same-origin
GETs: `/reference/latest.json`, fonts, and the app bundle. Zero POSTs, zero
XHR, zero external requests. The temp PDF and tab were removed afterwards.

**Still open:** CDSL and CAMS SUMMARY parsers exist in `web/lib/cas/` but are
**gated off** — the CDSL block reconstruction from pdf.js atoms does not yet
match casparser on a real bilingual Hindi/English statement, so the app now
fails with a clear message instead of showing a misleading empty card. CAMS
SUMMARY has no oracle PDF in the repo to validate against. Manual entry mode,
percentiles, and applying the additive contract proposals also remain.

npm audit is clean after upgrading Next.js to 16.4.6.

## Risks

| Risk | Mitigation |
|---|---|
| casparser's CAMS/CDSL/NSDL rules are subtle | Field-by-field parity harness against the Python oracle on real statements before any UI work |
| WASM/Pyodide bundle would be large and slow (or need `eval`) | Prefer a small TS port with `pdf.js`; WASM only if parity cannot otherwise be reached |
| "No persistence" is easy to violate accidentally | Automated grep/test for storage APIs and POSTs in the built bundle; CSP `connect-src 'self'` |
| Additive coverage needs many parsers | Rank by real-CAS frequency; protect the existing 148/150 core first |
| Contract proposals need owner approval | Proposals are isolated in `docs/V2_CONTRACT_PROPOSALS.md`; no frozen file is edited yet |

## Definition of done

A deployed static site takes a CAS PDF, produces a correct card + report with
no POST, no storage, no auth, and no user data in any network request; the full
Python suite still passes and the parity harness proves browser == oracle.
