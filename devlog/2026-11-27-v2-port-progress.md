# 27 Nov 2026 (late) — v2 Phase 1: three ports and a matching transaction tape

After the extraction spike I ported the three layers that sit between a PDF
and a card, each in its own folder so they could be built in parallel:

- `web/lib/engine/` — the pure six-stat engine. Its self-check passes and a
  synthetic two-fund case matched the Python oracle field-for-field.
- `web/lib/ingest/` — the CAS-to-Portfolio reducer. 59 self-check assertions,
  including a check that no investor/PAN/folio field leaks into the output.
- `web/lib/cas/` — the CAMS/KFintech DETAILED table reader on pdf.js.

## The line-splitting trap

My first parse found the right 7 schemes and all 7 ISINs but only 19 of the
oracle's 21 transactions. Widening the y-clustering tolerance to 2–3pt got the
missing redemption back but also turned every "NAV on ... : INR ..." footer
into a fake MISC row (27 transactions, 7 MISC instead of 1). PDFium groups
those atoms differently from pdf.js.

The fix was deliberately narrow: merge a bare-date line into the following
line, and merge a date+numbers-only line into the following text-only line,
only when their baselines are within 3pt and the next line is not a known
footer anchor. That recovered both missing rows without inventing NAV
transactions.

Result on `CAMS_CAS.pdf`: 4 folios, 7 schemes, 21 transactions, per-scheme
counts `[2,2,5,4,2,2,4]` and the same transaction-type sequence as casparser.
Still 4 balance-reconciliation warnings where the oracle has none, so this is
structural parity, not yet full parity.

## What this is not

There is still no field-by-field `Result` comparison, because the browser has
no reference-data bundle yet (curated Parquet → static JSON). The old
`/api/analyze` POST path and the Next.js intake page are untouched. No
persistence or auth work was added.

## Next

Export the curated contract datasets to same-origin static JSON, wire the
intake page to the in-browser path, delete `/api/analyze`, then run the
field-by-field `Result` and privacy/network gates before touching the card UI.
