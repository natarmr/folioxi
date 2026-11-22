# 2026-11-22 — 03: Everything is a little bit different

## What I set out to do

Open all the workbooks, describe their structure, and get an EDA report out of real
numbers. I expected five variants of the same spreadsheet. I got five different ideas
of what a spreadsheet is.

## What actually happened

The first pass through my parser said **Nippon and PPFAS had zero equity holdings**. That
was obviously wrong — I could see hundreds of equity rows. The bug was subtle: in those
files the top section says `Equity & Equity related`, and the very next text-only row
says `(a) Listed / awaiting listing on Stock Exchanges`. My section tracker overwrote
the top-level label with the subsection, so "equity" vanished. After fixing it to keep
a top-level section and append subsections, Nippon had 4,144 equity rows and PPFAS 301.
This is exactly the kind of mistake a hardcoded row range would hide until a future
month changed the layout.

Second surprise: **HDFC writes percentages as `9.28`, Nippon and PPFAS as `0.032`**. SBI
is inconsistent *within one workbook*. I infer the scale per sheet from the largest
weight (anything >1.5 must be a percentage) and normalise to 0–1. If I had assumed one
unit, half the overlap numbers would have been 100× off.

Third: ICICI's scheme names initially all came through as `ICICI Prudential Mutual Fund`
because that is the first cell with the word "fund" in every file. The actual scheme name
is one row below. After adding explicit per-AMC name rules, the scheme-join rate jumped
from 29.9% to 82.2%, and after separating coverage gaps from real drift it is **97.8% of
schemes that actually have a parsed holdings sheet** (88 of 90). The two real drifts:
`SBI Small Cap Fund` vs `SBI Smallcap Fund`, and a Nippon flexi-cap name variant. The
other 17 misses are simply HDFC schemes I never downloaded — I only grabbed five of its
92 equity files.

Fourth, and my favourite: the smoke test produced **95% overlap between HDFC Flexi Cap
and HDFC Small Cap**. Clearly impossible. I had searched scheme names with `contains
"Small Cap"`, which also matches the phrase "large cap, mid cap & small cap stocks" in
HDFC Flexi Cap's own category text. Selecting by scheme ID instead gave a believable
**3.0%** for that control pair, and **30.4%** for PPFAS Flexi vs HDFC Flexi (20 shared
ISINs, mostly large banks and IT names). A good reminder that a suspiciously clean
result is usually a bug, not a discovery.

Stock identity was less dramatic but more important: 34.9% of stock ISINs appear under
more than one name spelling (`BSE Limited` / `Bombay Stock Exchange Limited (BSE)`), and
12.4% of names map to several ISINs (mostly different bond series of the same bank).
ISIN is the only sane join key.

TER turned out to be richer than expected: the 2026 restructure publishes four cost
components plus a total, and the components add up exactly. I will use **Total TER of
the plan held**, not base TER — base alone hides about 0.5 percentage points.

## Decisions and why

Recorded in `docs/DECISIONS.md`: ISIN as primary key, plan/option collapse, Total TER,
parser order, and a top-level-section-based equity filter. The full report is in
`docs/EDA_REPORT.md`.

## What's next

Commit the EDA, then hand back the verdict, the three biggest findings and the open
questions about AUM, HDFC bulk fetching and foreign holdings. Nothing product-shaped
gets built in this run.
