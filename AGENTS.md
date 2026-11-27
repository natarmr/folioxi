# AGENTS.md — fundface

## Current state (24 Nov 2026)

The research-only phase is over. `main` is the integration branch and contains all three planes:

- **Pipeline** (`src/fundface/pipeline`, `parsers`, `ingest`) — builds monthly contract datasets into `data/curated/`.
- **Engine** (`src/fundface/engine`) — pure functions turning a `Portfolio` into a PII-scanned `Result`; writes nothing, reads reference data **only** via `fundface.contract`.
- **Local-first card** (`web/` static frontend + `scripts/run_local_cas.py`, `scripts/analyze_cas_reports.py`). CAS PDFs are parsed locally; nothing is uploaded. The stricter "parse inside the browser" variant is still not built.

`docs/ARCHITECTURE.md` still describes the original *intended* map. Trust code, README and `docs/{ENGINE,SCORING,DEPLOYMENT,PIPELINE_STATUS}.md` over that doc.

## Commands (and what they actually do)

- `uv sync --frozen`, `uv run pytest`. pytest config: `testpaths=tests`, `pythonpath=src`, `addopts=-q` — always call through `uv run`.
- Full suite is slow and mostly offline: **~100 s, 115 passed / 2 skipped** at last run. The skips are the opt-in real-data E2E and the optional-API tests.
- Single test: `uv run pytest tests/test_contract.py::test_validate_all_clean`.
- Real curated bundle (opt-in regression): PowerShell `$env:DATA_ROOT = 'D:\code\gitcas\data\curated'; uv run pytest tests/test_real_data_e2e.py`. `DATA_ROOT` must be the **month parent** (`data/curated`), not `data/curated/2026-10`; default is `tests/fixtures/curated`. `DEFAULT_MONTH = "2026-10"`.
- API tests need the optional extra: `uv run --extra api python -m pytest -q` (FastAPI/httpx are not hard deps).
- Pipeline: `uv run pipeline run --month 2026-10` (idempotent no-op if unchanged), `--amc HDFC,SBI`, `--resume` to force regeneration. Output: `data/curated/<YYYY-MM>/` with `quality_report.{json,md}`, `unmatched.csv`, `manifest.json`.
- Serving the card: from `web/`, `py -3.12 -m http.server 8000`. The sample button uses `fetch` so it needs HTTP; the file picker works from `file://`. No build step or network calls.
- Scripts that use relative paths (`scripts/eda_*.py`, `smoke_overlap.py`, `build_fixtures.py`) must run from the repo root. CAS scripts use absolute `ROOT` paths.

## Branch/worktree layout

`main` has the merged pipeline, engine and web card. Two older worktrees remain behind it: `D:/Code/track-a/pipeline` (`track-a/pipeline-data`) and `D:/Code/track-b/engine` (`track-b/engine`). `backup/track-a-precontract` and `backup/track-b-precontract` hold preserved pre-contract work — do not delete.

The monthly GitHub workflow checks out `track-a/pipeline-data`, runs the pipeline and commits curated data back to that branch. This repo has **no GitHub remote**, so hosted-runner reachability is unverified (`docs/runtime/reachability.txt` records it on real runs); no proxy/IP evasion is used.

## Frozen contract — still the change-control bottleneck

- `src/fundface/contract/` (`schemas.py` = source of truth, `loader.py` = only access layer), `docs/CONTRACT*.md` and `tests/fixtures/curated/` are frozen at v1.0. Neither track edits them directly: propose via an entry in `docs/CONTRACT_CHANGES.md`; the contract owner applies it. 1.x changes are additive only; breaking changes need 2.0.
- v1.0.1 added only two `ter` rows for the benchmark fund — no schema/unit change.
- Engine rule: never read Parquet or guess paths. `engine/contract_adapter.py` is the single translation point (contract percent → engine fraction, lower-case enums → title case). Tests inject `FakeReference`; engine code only calls the `ReferenceData` protocol.
- `validate_dataset` rejects missing columns, duplicate PKs, nullability, enums and ranges, but **row-validates only the first 2000 rows**; extra columns are allowed.
- Unit/key traps:
  - Contract `weight_pct` and TER are **percent**; the adapter divides by 100. `eda.overlap.pairwise_overlap` expects fractions.
  - Cash/debt/T-bills/derivatives are excluded from `holdings`; `fund_master.residual_pct = 100 − Σweight_pct`. Never invent a synthetic cash row.
  - Key holdings by **ISIN, not name** (59.6% of ISINs have multiple spellings); non-`INE` foreign holdings are included and flagged.
  - Collapse Direct/Regular and Growth/IDCW to one `scheme_id` via `plan_isins` before joining.
  - Fee drag = `ter.total_ter_pct` for the held plan, never `base_ter_pct` (2026 restructure). FEE is scored from **absolute** value-weighted TER; benchmark TER is optional analytics only.
  - Benchmark is a row (`BENCH_NIFTY50_HDFC_DG`, AMFI `119063`, `is_benchmark=True`), not a magic constant.
  - `NAVAll.txt` bridges CAS `INF...` ISINs to disclosure names.
- Public API shape: `analyze(portfolio, reference) -> Result`. `docs/result.schema.json` is generated from `Result.model_json_schema()` — regenerate it when a `Result` field changes.

## Privacy rules (hard constraints, not style)

- `cas_inbox/.gitignore` ignores everything except its own `.gitkeep`, `.gitignore`, `README.md`. Never remove or narrow it; never commit a CAS PDF or `.env`.
- CAS passwords live in `cas_inbox/.env` (`CAS_PASSWORD=`, `CAS_PASSWORD_CAMS=`; any key containing `PASSWORD`, `=` or `:` works). `analyze_cas_reports.py` tries every configured password on every PDF; shell env wins over the file; values are never printed.
- `casparser` is called with its **default backend**, no `mupdf` extra (GPL/AGPL licensing risk for hosting). Do not add that extra.
- `find_pii()` scans every generated Markdown/JSON and the browser render; a hit refuses to write or render. `web/app.js` mirrors the engine's `[6-9]\d{9}` mobile rule — keep them in sync. All test portfolios are synthetic.
- CAMS statements have dated transactions (all six stats computable); CDSL/NSDL statements are holdings-only, so RET and DSC stay `null` with a stated data need. Unmapped schemes are reported, never dropped.

## Data quirks worth knowing before changing data code

- `data/raw/` and `data/interim/` are gitignored; `data/MANIFEST.csv`, `data/curated/**`, `data/aliases_committed.csv` and test-fixture CSVs are committed via explicit gitignore exceptions. No personal CAS data is ever fetched here.
- Coverage is **148/150 within the five target AMCs**, not a global top 150 — the global ranking spans ~25 AMCs. Fuzzy name suggestions (`unmatched.csv`) are never auto-accepted (a "Nifty 500" vs "Nifty 50" near-miss scored 0.98).
- `nav_history` must be a **daily** trading series; the pipeline hard-fails a month that is not (month-end sampling used to distort RET/RSK silently). Hard validation failures replace a bad month with the previous good month; missing TER/NAV and row drift are warnings.
- AMFI AAUM is in ₹ lakh; the pipeline divides by 100 for `aum_cr` (₹ crore). Repeated stock ISINs are summed, not dropped. Mojibake stays in `raw_name`; `canonical_name` is display-only.
- `scripts/build_fixtures.py` is a one-off that does **not** re-run EDA; it rebuilds `tests/fixtures/curated/` from `data/interim` + NAVAll/TER + AMFI NAV history. Fixtures are contract-owner territory.
- `amfipy`'s hardcoded 60 s timeout fails on the large TER file; `scripts/fetch_ter.py` uses the same endpoint with 300 s. Never guess AMC disclosure URLs (monthly names vary) — scrape the page.

## Where to look first

`README.md` (commands), `docs/CONTRACT.md` (dataset shapes/change rules), `docs/ENGINE.md` + `docs/SCORING.md` (interface and every formula), `docs/PIPELINE_STATUS.md` (coverage/gaps), `docs/DEPLOYMENT.md` (card + CI caveats), `docs/DECISIONS.md` (why, and rejected alternatives), `devlog/README.md` (chronological notes). Before adding a stat or dataset, check whether a decision already fixed its shape — several "obvious" choices (name joins, base TER, per-plan rows, synthetic cash, Newton-as-solver, proxying RSK from category volatility) were explicitly rejected.
