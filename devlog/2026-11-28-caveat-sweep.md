# 28 Nov 2026 — Removing the v2 caveats

Started from the list of caveats and worked down it.

**Removed:**
- *XIRR mismatch.* The statement prints two date layers for two redemption
  rows; pdf.js kept the wrong one. A narrow correction uses an unused bare-date
  line on the same page when a redemption repeats the previous transaction's
  date. Browser now matches the oracle's XIRR (`-0.10193478912115098`) and
  excess return exactly, with all card fields already matching.
- *15 MB reference download.* The export is columnar, so the same bundle is
  7.8 MB; `web/lib/reference.ts` expands it client-side.
- *Vulnerable dependency.* Next.js 16.4.6; `npm audit` reports 0 findings.
- *No browser network proof.* A real Brave trace on a decrypted test CAS showed
  only same-origin GETs and zero POSTs/XHR/external requests. No real password
  was used and the temp file was deleted.
- *Hidden result-JSON button.* It is now a small secondary link.

**Not removed yet:**
- CDSL and CAMS SUMMARY. Both ports exist, but CDSL could not be validated on
  the real bilingual statement: pdf.js atoms still do not reconstruct the same
  cells as PDFium, so the app refuses those files with a clear error rather
  than rendering a false empty card. CAMS SUMMARY has no oracle PDF here.
- Manual entry mode and percentiles were never started.
- The separate workstream's `/export/*` dev API is Python-side and not called
  by the website; the privacy gate permits it explicitly.

Also fixed a latent `flatMap(wordsOnLine)` bug that passed the array index as
the min-gap argument, and added real pdf.js atom ids to `Char` so the CDSL
cell reconstruction can eventually match PDFium.

Checks: `npm run build`, `npm run check:privacy`, CAMS field-parity harness all
green.
