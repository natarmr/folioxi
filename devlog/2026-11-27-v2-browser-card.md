# 27 Nov 2026 (late) — v2 card is now browser-only

The last server dependency is gone. `web/app/api/analyze/route.ts` no longer
exists, and the intake page no longer posts a PDF anywhere. It fetches a public
reference bundle and a pdf.js worker from the same origin, parses the CAS in
memory, scores it with the TypeScript engine, runs the PII guard, and renders.
The password lives in component state and is cleared after a successful parse.

## Parity

I exported the curated Parquet datasets to `web/public/reference/latest.json`
(15.3 MB, public data only) and built a full-path harness. On `CAMS_CAS.pdf`
the browser produces the oracle's card exactly: all six stats (90/99/97/84/8/48),
overall 71, gold, "The Mixed Bag", seven schemes with identical per-scheme units
and values, and the same warning/data-need counts.

Getting there took two parser fixes:

1. pdf.js does not expose six of the seven "Closing Unit Balance" footer
   atoms. The same number is printed in the last row's running balance column,
   so the parser now falls back to it.
2. Two table rows needed a bare-date/text-only merge; a global tolerance
   would have swallowed NAV footers instead.

## Still not exact

XIRR differs (-0.1183 browser vs -0.1020 Python) because this statement
renders two date layers for two redemption rows and pdf.js keeps the wrong
one. RET is clamped at 99 in both, so the card is unaffected, but this is a
real gap and is recorded in `docs/V2_PLAN.md`.

## Gates now green

- `npm run typecheck`
- `npm run build` — static routes only, no API route
- `npm run check:privacy` — no POST, storage, cookie or beacon in product code
- `uv run pytest` — unchanged Python suite still passes

There is no browser network trace yet; the privacy check is static analysis,
not proof. CDSL/NSDL and CAMS SUMMARY are still unported.
