# 28 Nov 2026 — Static-only cleanup

The hosted site will live at `folioxi.ramratan.in` via Cloudflare Pages, and a
Python export service on a laptop would have to stay on for the download buttons
to work. Removed that dependency entirely.

- Deleted the CARD PNG / REPORT PDF buttons and their handlers from
  `web/components/ReportView.tsx`; the report now only has a back button.
- Deleted `web/lib/export.ts`, `scripts/serve_export_api.ps1` and
  `docs/EXPORT_SERVICE.md`.
- CSP is now `connect-src 'self'` with no external origin, in both Next.js
  headers and the `<meta>` fallback in the static export. Verified the built
  `web/out/index.html` contains only same-origin connect-src.
- Removed `NEXT_PUBLIC_EXPORT_API_BASE` from the workflow build step.
- `check:privacy` now fails on **any** POST in product code, with no `/export/*`
  exemption.
- Updated README, `docs/AUTO_REFRESH.md` and `docs/V2_PLAN.md`.

The product is now genuinely 100% static: GitHub Actions refreshes public data
and publishes `web-bundle`; Cloudflare Pages serves it; every CAS is parsed and
scored in the visitor's browser. No laptop, tunnel, backend or GitHub variable
is needed.

Checks: normal build, static export build, and `npm run check:privacy` all pass.
