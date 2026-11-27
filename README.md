# fundface

A free, privacy-first website for Indian retail mutual fund investors. Upload a CAS
(Consolidated Account Statement — the statement CAMS/KFintech emails you), get a
FIFA-style player card rating your portfolio out of 99 on six stats: diversification,
returns, fees, concentration, SIP discipline and risk. Parsing happens in your browser;
nothing is stored.

**Status (24 Nov 2026): analysis backend and static card are functional.** The
frozen v1 contract, monthly data pipeline, six-stat engine, real-CAS ingest
(CAMS transactions + CDSL/NSDL holdings) and PII-guarded Markdown/JSON reports
are built and tested. See [SCORING.md](docs/SCORING.md) for every formula and
[ENGINE.md](docs/ENGINE.md) for the engine interface.

- [Scope](docs/SCOPE.md) — what v1 includes, plus the locked v2 scope
- [v2 plan](docs/V2_PLAN.md) — phases, gates and the in-browser parsing spike
- [v2 contract proposals](docs/V2_CONTRACT_PROPOSALS.md) — additive 1.x only, awaiting owner approval
- [Architecture](docs/ARCHITECTURE.md) — intended components and data flow
- [Contract](docs/CONTRACT.md) — dataset shapes and change rules
- [Data sources](docs/DATA_SOURCES.md) — where data comes from, licences, caveats
- [Decisions](docs/DECISIONS.md) — running decision log
- [Scoring](docs/SCORING.md) / [Engine](docs/ENGINE.md) — stats and API
- [Deployment](docs/DEPLOYMENT.md) — static card, data refresh, CI caveats
- [EDA report](docs/EDA_REPORT.md) — findings from the data exploration
- [Devlog](devlog/README.md) — build notes, written as I go

## Setup

Python 3.11+ and [uv](https://docs.astral.sh/uv/) are expected.

```bash
uv sync            # create .venv and install dependencies
uv run pytest      # run tests
```

Raw data lives in `data/raw/` and is gitignored; every download is recorded in
`data/MANIFEST.csv`. No personal CAS data is ever fetched or committed in this repo.

## Track A — monthly data pipeline

This branch builds the frozen contract datasets in `docs/CONTRACT.md`.

```bash
uv run pipeline run --month 2026-10          # idempotent; no-op if inputs unchanged
uv run pipeline run --month 2026-10 --amc HDFC --resume
```

Outputs are Parquet under `data/curated/<YYYY-MM>/`, with `quality_report.json/md`,
`unmatched.csv` and `manifest.json`. See [PIPELINE_STATUS.md](docs/PIPELINE_STATUS.md)
for coverage and known gaps.

## Track B — engine and reports

```bash
uv run pytest                                  # fixtures (default DATA_ROOT)
DATA_ROOT=data/curated uv run pytest            # real curated bundle
uv run python scripts/analyze_cas_reports.py --cas-dir cas_inbox --emit-json
```

The last command parses local CAS PDFs (never uploads them) and writes PII-scanned
Markdown + `Result` JSON into `cas_inbox/reports/`. CAS passwords live in the
gitignored `cas_inbox/.env`.

## The card

`web/` is a dependency-free static frontend. Serve it with
`py -3.12 -m http.server 8000` from `web/`, then load the synthetic sample or a
real `*_result.json`. See [web/README.md](web/README.md) for the privacy boundary.
