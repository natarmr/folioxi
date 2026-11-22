# 2026-11-22 — 01: Scoping and setup

## What I set out to do

Turn a blank folder into a repo I can do data work in: pick a name, write down what
v1 is and isn't, set up Python and tests, and make a clean first commit. Nothing
product-shaped yet.

## What I tried and what happened

The folder `D:\code\gitcas` was empty. Git 2.55 was there. `python` wasn't on PATH, but
`py` was, and it pointed at Python 3.12 — fine, the project asks for 3.11+. `uv` (a
fast Python package manager) wasn't installed, so I installed it with
`py -m pip install uv`; that gave me uv 0.13.9.

I picked the working name **fundface**. A "CAS" is the Consolidated Account Statement
that CAMS/KFintech emails an investor — it's the list of all their mutual fund holdings.
The product idea is to turn that list into a FIFA-style player card, so "fund face"
stuck. I kept the name generic enough to draw original art around it.

I ran `git init`, set a local author identity, and made the folder tree:

```
docs/  devlog/  data/raw/  data/interim/
src/fundface/{ingest,parsers,eda}/  scripts/  tests/
```

The main trade-off in `.gitignore`: keep the `data/` folders in git (via empty `.gitkeep`
files) but ignore their contents. Raw disclosure spreadsheets and anything derived from
a real CAS could contain personal or licensed data, so those bytes must never be
committed. The exception is `data/MANIFEST.csv`, which is just provenance metadata —
source, URL, timestamp, hash, size — and is safe to commit.

For tooling I chose `pyproject.toml` with a `src/fundface` package, hatchling as build
backend, and pytest. I also wrote one small pure function now: `pairwise_overlap`, the
"sum of the smaller weight over stocks both funds hold" number. A small overlap means
two funds invest in mostly different companies; a large one means they're nearly the
same bet. Three tiny tests cover it.

A finance note for future-me and for readers: a mutual fund's **NAV** (Net Asset Value)
is its per-unit price, and a holding's weight is usually quoted as a percentage of the
fund's NAV. A stock's **ISIN** is a 12-character unique ID (equity stocks usually start
`INE`); the fund scheme has its own ISIN too (usually `INF`). Unique IDs matter because
two funds can hold "the same stock" under slightly different names.

## Dead ends / surprises

- `python` not being on PATH was a small surprise; `py` is the Windows launcher and is
  the reliable command here.
- `uv sync` printed a hardlink warning (different filesystems) but installed all 23
  packages correctly. Tests pass: `3 passed`.

## Decisions and why

Recorded in `docs/DECISIONS.md`. Short version: uv + src-layout + pytest, scope locked
to equity funds only, client-only parsing, manifest-but-no-raw-data.

## What's next

Fetch the monthly equity disclosure files for five fund houses (Nippon, HDFC, SBI,
ICICI Prudential, PPFAS), plus AMFI's NAV and TER files. I will scrape the AMC
disclosure pages for links rather than guessing URLs — the filenames change every
month. Then I'll explore what's actually inside those spreadsheets.
