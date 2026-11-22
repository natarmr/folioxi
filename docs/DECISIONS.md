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

## 2026-11-22 — Canonical holdings key is ISIN, not instrument name
- **Why:** 34.9% of ISINs have >1 name spelling across AMCs (`Ltd.` vs `Limited`); 12.4%
  of names map to multiple ISINs (mostly debt series). Name joins would both miss and
  mis-merge stocks.
- **Rejected:** name-based key, fuzzy name-only joins.

## 2026-11-22 — Collapse Direct/Regular and Growth/IDCW to one portfolio before joining
- **Why:** 472 NAVAll (AMC, name) groups have exactly 6 scheme ISINs — the different
  plans/options share one underlying portfolio. Joining each plan separately would
  multiply work and break overlap.
- **Rejected:** treating each plan/option as a distinct fund.

## 2026-11-22 — Use Total TER of the held plan (Oct 2026), not base TER
- **Why:** since the 2026 restructure the four components sum exactly to Total TER;
  BER alone omits ~0.5 pp that the investor actually pays. Regular median 2.15% vs
  Direct 1.01% makes plan detection from the CAS necessary.
- **Rejected:** BER-only input, Nov TER (month mismatch with holdings).

## 2026-11-22 — Parser order: Nippon, ICICI, PPFAS, SBI, HDFC
- **Why:** ascending format fragmentation; HDFC needs a per-scheme download loop and a
  browser-style UA.
- **Rejected:** alphabetical order (front-loads the hardest format).

## 2026-11-22 — Fund universe needs AMFI Average AUM (proposed, not fetched)
- **Why:** neither NAVAll nor TER has an AUM column; the top-150 cannot be ranked
  without it. `amfipy` already wraps the AMFI endpoint, so it is the cheapest source.
- **Rejected:** proxying AUM by NAV or by number of holdings (no factual basis).

## 2026-11-22 — Equity filter uses top-level section + ISIN regex
- **Why:** subsection headers such as "(a) Listed..." erase the word "equity" in three
  AMCs; naive state tracking produced 0 equity rows for Nippon and PPFAS. Negative
  derivative subtotals must also be excluded before overlap.
- **Rejected:** row-range hardcoding (breaks monthly), name-only filtering.
