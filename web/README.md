# FolioXI card

## v2 front-end (browser-only)

The card is a static Next.js app. A CAS PDF is read by `pdf.js`, parsed and
scored in the browser by `lib/cas`, `lib/ingest` and `lib/engine`, then rendered
after the PII gate. There is **no server route, no PDF upload, no storage, no
account and no login**. The password is held in component state for the tab and
cleared after a successful parse. Reference data ships as a same-origin static
bundle in `public/reference/latest.json` (exported from the frozen contract by
`scripts/export_web_reference.py`).

```powershell
cd D:\code\gitcas\web
npm install
npm run dev          # http://127.0.0.1:3000
```

`npm run build`, `npm run typecheck` and `npm run check:privacy` verify it. The
privacy gate fails the build if a POST path, storage API, cookie access or
telemetry beacon reappears in `app/`, `components/` or `lib/`.
The **SCOUT SAMPLE** button uses `public/sample-result.json` (synthetic). The
password field has a show/hide toggle; after a drop, the intake area shows a
live step-by-step status ("loading reference data", "reading PDF", "extracting
transactions", "matching and scoring") and a final line with the measured parse
time and fund/transaction counts. Loading a saved Result JSON is a small
secondary link, not the main flow.

`/methodology` is a static "How it works & glossary" page with plain-language
explanations, the exact scoring formulas, the overall/tier/archetype rules, a
31-term glossary and an explicit "what we cannot calculate" section. It is
linked from the header on the intake page and from the report view. The page is
a five-page HUD-style interface (tabs + prev/next) so no single screen is a long
scroll; the content data lives in `lib/methodology-data.ts`.

`HoloPlayerCard` caches the captured foil image in memory per `Result`, so the
report view reuses the intake page's capture instead of re-rendering a plain
card. While a first capture is in flight the component shows a sized shimmer
placeholder, never the unstyled fallback card.

Prism lives in `components/Prism.tsx` (`components/Prism.css`), mounted behind
the report in `components/ReportView.tsx`; its colour bands come from
`lib/tiers.ts`. DotField (`components/DotField.tsx` + `.css`) is the interactive
green-to-gold dot background on the intake page in `app/page.tsx`. HoloCard
(`components/HoloCard.tsx` + `.css`) gives the generated card a gold foil finish;
`components/HoloPlayerCard.tsx` captures the real PlayerCard to an image (via
`html-to-image`) so the foil follows the actual scores, falling back to the plain
card if capture fails. `components/LatticeLoader.tsx` + `.css` show the timed
"Parsing CAS" state while the local engine works. Card geometry is in
`components/PlayerCard.tsx`, styles in `app/globals.css`.

## Static card (previous, still present)

A dependency-free HTML/CSS/JS player card for an engine `Result`. It never
makes network calls and never uploads a CAS file.

## Run

```powershell
cd D:\code\gitcas\web
py -3.12 -m http.server 8000
```

Open `http://localhost:8000/`. Click **Load synthetic sample** for a PII-free
example, or choose a real `*_result.json` file from `cas_inbox/reports/`.
Opening `index.html` directly also works for the file picker; the sample button
needs the tiny local server because browsers restrict `fetch` on `file://`.

## Producing a real result JSON

CAS parsing stays on your machine — the PDF is never uploaded anywhere:

```powershell
cd D:\code\gitcas
$env:DATA_ROOT = 'D:\code\gitcas\data\curated'
uv run python scripts/analyze_cas_reports.py --cas-dir cas_inbox --emit-json
```

The reporter writes PII-scanned `*_result.json` files beside the Markdown
reports. The card reads only that reduced, PII-scanned JSON.

## Privacy boundary

- CAS PDFs stay in `cas_inbox/` (gitignored) and are parsed locally by
  `casparser` in the Python process.
- Only fund identifiers, dated amounts and derived analytics enter `Result`;
  investor name, PAN, email, phone and folio never do.
- The reporter refuses to write any report or JSON that trips `find_pii()`.
  The card repeats a light PII guard on load and refuses to render a hit.
- The stricter "parse the PDF inside the browser itself" variant is not
  implemented; this is a **local-first** path, not a hosted service.

## Card contents

- Overall rating, tier, archetype, and the new `composition` tag that keeps the
  index-only signal visible even when the archetype is "The All-Rounder".
- Six stat bars labelled from `Result.stat_labels`, including the explicit
  warning that RSK is current-basket volatility, not historical account risk.
- Under-the-hood metrics, warnings, data needs and unmapped schemes.
