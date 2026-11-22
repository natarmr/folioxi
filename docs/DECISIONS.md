# Decisions

Running log: decision, why, alternatives rejected. Update in place; newest at bottom.

## 2026-11-22 — Project name: fundface
- **Why:** short, memorable, describes the FIFA-style "player card for funds" concept;
  leaves room for original art.
- **Rejected:** names tied to "gitfut" or "CAS" clones (derivative feel), long names.

## 2026-11-22 — Python 3.11+, uv, src-layout, hatchling, pytest
- **Why:** `uv` is fast and reproducible; Python 3.12 is available locally and satisfies
  `>=3.11`. `src/fundface` with hatchling avoids import-path hacks; pytest with
  `pythonpath=["src"]` is minimal.
- **Rejected:** poetry (uv available via pip), conda, no build backend, notebook-only repo.

## 2026-11-22 — Lock v1 scope as written in SCOPE.md
- **Why:** brief provides an explicit in/out list; treat it as fixed to keep EDA focused.
- **Rejected:** adding debt/hybrid, demat stocks, percentiles, SEO, extension (all out).

## 2026-11-22 — Two data planes: client-only live path, static monthly reference data
- **Why:** "nothing stored" is easiest to guarantee if the CAS never leaves the browser;
  the six stats need shared holdings data, which can be precomputed and shipped static.
- **Rejected:** server upload/parse (violates privacy premise), per-user server queries.

## 2026-11-22 — Raw data gitignored, `data/MANIFEST.csv` committed
- **Why:** raw files may be licensed or contain personal data; a manifest gives
  provenance without committing bytes.
- **Rejected:** committing raw disclosures (licence/storage risk), no manifest.

## 2026-11-22 — Never guess AMC disclosure URLs; scrape the disclosure page
- **Why:** link names vary by month; guessing creates 404s and false "missing month"
  conclusions.
- **Rejected:** hardcoded URL templates.
