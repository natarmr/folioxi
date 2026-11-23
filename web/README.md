# fundface card (static, local-only)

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
