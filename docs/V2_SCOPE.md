# FolioXI v2 — scope and plan

## Goal

FolioXI becomes a **browser-only** product: a CAS PDF is selected, parsed,
scored and rendered as a holo player card entirely in the browser. No server
API, no Python runtime in the request path, no uploaded statements. The v1
Python engine stays as the parity oracle; the contract and curated data stay
frozen.

## Why v2 exists

v1 (`web/` static card) and the current Next.js front-end depend on
`/api/analyze`, which shells out to `scripts/analyze_cas_reports.py`. That works
locally but cannot be deployed as a static site and keeps a server in the loop.
The front-end now has everything needed to remove that dependency:

- `web/lib/engine/` — dependency-free TypeScript port of `fundface.engine`
  (`analyze(portfolio, reference) -> Result`).
- `web/lib/cas/` — CAMS text/lines parsing beginning to mirror `casparser`.
- `pdfjs-dist` — browser PDF text extraction.
- `web/lib/pii.ts` — browser mirror of `find_pii()` (PAN/email/`[6-9]\d{9}`).

## In scope for v2

1. **Branding** — FolioXI everywhere user-facing: page title, metadata, brand
   mark, card signature, docs. (Done in the current working tree.)
2. **Presentation** — full-viewport, edge-to-edge intake and report; DotField
   green→gold intake background; HoloCard gold foil on the generated card;
   Prism background during the report walkout; LatticeLoader during parsing.
   (Done.)
3. **Browser PDF pipeline** — `pdfjs-dist` extracts text; `lib/cas` builds the
   `Portfolio` shape from `lib/engine/models.ts`; password handling stays in
   the browser session and is never persisted or logged.
4. **Browser engine** — feed a `ReferenceData` provider built from a versioned,
   public curated bundle (`createContractReference`) into `analyze()`.
5. **PII gate before paint** — `safeResult()` runs on every browser-produced
   Result; a hit refuses to render. No investor name/PAN/email/phone/folio in
   the DOM, localStorage or console.
6. **Remove the server path** — delete `app/api/analyze/route.ts` once the
   browser pipeline reaches parity; the Next.js app can then be exported as a
   static site.
7. **Parity testing** — compare browser `Result` JSON against the Python oracle
   on synthetic fixtures first, then on real CAS statements held locally by the
   owner. Scores, tier, archetype, stat labels and warning strings must match.
8. **Sample path** — keep `public/sample-result.json` for a no-PDF, no-password
   demo and for smoke tests.

## Explicitly out of scope for v2

- Any change to `src/fundface/contract/`, `docs/CONTRACT*.md`, the scoring
  formulas, or `data/curated/` shapes. The port must match v1, not redefine it.
- Committing real CAS PDFs, `.env` passwords or personal Result JSON.
- Accounts, databases, hosted parsing, payments, mobile apps.
- New card stats: the six `DIV/RET/FEE/CON/DSC/RSK` codes stay.
- Backwards-compat work for the old static `index.html`/`app.js` beyond keeping
  the files present.

## Delivery phases

| Phase | Work | Exit criterion |
|---|---|---|
| 0 — Baseline | Freeze current UI; record Python oracle outputs for fixtures | Fixtures + expected Result JSON committed under `tests/fixtures/` |
| 1 — CAS text | Finish pdf.js line clustering; CAMS + CDSL/NSDL statement detection | `spike-extract` output matches the Python extractor's hashed lines |
| 2 — Portfolio | Build `Portfolio` from parsed lines (holdings, dated cash flows, public IDs only) | Parsed portfolio equals Python `portfolio_from_cas` on fixtures |
| 3 — Reference | Ship a versioned curated bundle and a client `ReferenceData` provider | `analyze()` matches the oracle's six stats and overall on fixtures |
| 4 — UI wire | Replace `/api/analyze` call with the in-browser pipeline; keep LatticeLoader for the work phase | Card renders without any network POST; sample button still works |
| 5 — Cleanup | Delete the API route and Python dependency from the web app; `next build` as static export | `npm run build` succeeds with no server route |
| 6 — QA | PII scan, reduced motion, keyboard, mobile width, real-CAS trial by owner | No PII hits; parity on at least one real statement |

## Risks / decisions to confirm

- **Password UX**: v1 reads `cas_inbox/.env`. In the browser the password must
  be entered per session (never saved). Confirm whether a single password field
  is enough or CAMS/CDSL need two fields.
- **Reference bundle size**: the curated month is large; decide whether to ship
  a reduced public bundle (fund master + TER + NAV windows) or paginate it.
- **CDSL/NSDL**: holdings-only statements leave RET/DSC null; keep the existing
  data-need notes rather than inventing history.
- **WebGL context budget**: Prism + DotField + HoloCard are live on the intake
  page; keep HoloCard to one mounted instance and capture the card image once
  per result.
- **Static export**: Next.js `output: "export"` once the API route is gone;
  confirm the font and sample assets resolve under a sub-path deploy.
