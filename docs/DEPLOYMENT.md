# Deployment notes (v1)

> **v2 direction (2026-11-26):** this local-first path is being replaced by a
> static website that parses the CAS entirely in the browser — no `/api/analyze`,
> no server-side Python, no storage, no accounts. See `docs/V2_PLAN.md`. The
> notes below describe the current v1 deployment.

## What is actually deployed

The v1 card is a **static frontend**. There is no application server, database
or user accounts. The only data it consumes is a `Result` JSON produced by the
local engine and already scanned by `find_pii()`.

```
cas_inbox/*.pdf  --local casparser-->  analyze()  --PII scan-->  Result JSON  --> web/index.html
```

CAS PDFs never leave the machine. The browser receives only public fund
identifiers and derived numbers. The stricter "parse the PDF inside the
browser" variant is future work; this is a **local-first** path, not a hosted
CAS service.

## Serving the card

From any machine with the repo checked out:

```powershell
cd web
py -3.12 -m http.server 8000
```

Then open `http://localhost:8000/`. Files can also be opened directly with the
file picker; the sample button needs HTTP because browsers restrict `fetch` on
`file://`. Any static host can serve `web/` unchanged — there are no build
steps, dependencies or API calls.

## Reference data refresh

`data/curated/2026-10/` is committed, so the engine works offline. To refresh
or add a month:

```powershell
uv run pipeline run --month YYYY-MM --resume
```

The pipeline is idempotent, caches downloads and NAV chunks, and hard-fails a
month whose NAV series is not daily. `.github/workflows/monthly-pipeline.yml`
runs on the 3rd/8th/13th plus manual dispatch and commits curated data back to
the pipeline branch.

## CI / reachability — unverified

This repository has **no GitHub remote**, so a hosted-runner run could not be
exercised. Local HTTP requests to all five AMC/AMFI hosts succeeded; datacenter
IP reachability is unknown. The workflow writes actual HTTP statuses to
`docs/runtime/reachability.txt` on every hosted run. If datacenter IPs are
blocked, run `pipeline run` locally on a schedule or use a self-hosted runner.
No proxy or IP evasion is attempted.

## Privacy guarantees in code

- `scripts/analyze_cas_reports.py --emit-json` refuses to write any report or
  Result JSON that trips `find_pii()`.
- `web/app.js` repeats a light PII guard (PAN, email, mobile-like numbers) and
  refuses to render a hit. Its mobile regex matches the engine's
  `[6-9]\d{9}` rule so long numeric analytics do not trigger false positives.
- `cas_inbox/.gitignore` ignores every file except its own three text files,
  so a CAS PDF or `.env` cannot be committed accidentally.
