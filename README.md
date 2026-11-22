# fundface

A free, privacy-first website for Indian retail mutual fund investors. Upload a CAS
(Consolidated Account Statement — the statement CAMS/KFintech emails you), get a
FIFA-style player card rating your portfolio out of 99 on six stats: diversification,
returns, fees, concentration, SIP discipline and risk. Parsing happens in your browser;
nothing is stored.

**Status (22 Nov 2026): research / data-feasibility stage.** Only Phase 0 (scaffold,
docs) and Phase 1–2 (data acquisition + EDA) are in scope for this run. No frontend,
backend or scoring is built yet.

- [Scope](docs/SCOPE.md) — what v1 includes and how success is measured
- [Architecture](docs/ARCHITECTURE.md) — intended components and data flow
- [Data sources](docs/DATA_SOURCES.md) — where data comes from, licences, caveats
- [Decisions](docs/DECISIONS.md) — running decision log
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
