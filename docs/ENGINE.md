# Engine (Track B) — inputs, outputs, definitions

The engine is a set of pure functions: give it a portfolio and a read-only
reference provider, get a JSON-serialisable `Result` back. It has no frontend,
no database, no auth, no cache, and writes nothing to disk.

```
CAS PDF (parsed locally by the caller, in memory)
        │
        ▼  casparser output dict / object
portfolio_from_cas(...)  ─┐
manual entries ───────────┴─► Portfolio ──► analyze(portfolio, reference) ──► Result JSON
                                              │
                                              └─ reads ONLY via fundface.contract
```

---

## 1. What you need to run it

- Python 3.11+, `pydantic`, `pandas`/`pyarrow` (used by the contract layer).
- The shared access layer in `src/fundface/contract/` (tag `contract-v1.0`) and
  its curated fixtures in `tests/fixtures/curated/`. **The engine never reads
  these files itself** — it calls `fundface.contract.load_*` through the adapter
  in `src/fundface/engine/contract_adapter.py`.
- `casparser` is needed only for the local CAS script, installed **without** its
  mupdf extra. We call `casparser.read_cas_pdf()` with no `backend=` argument,
  so its default backend is used.

## 2. Inputs

### 2.1 Portfolio model (`fundface.engine.models.Portfolio`)
- `schemes`: list of `SchemeHolding`. Each has a canonical `scheme_id`, the
  public fund name, plan/option, an `is_index` flag, a dated transaction tape,
  `closing_units`, latest `nav` and `value = units × nav`.
- `unmapped_schemes`: CAS schemes that could not be joined. Reported explicitly,
  never dropped.
- `valuation_date`, `source` (`"cas"` or `"manual"`), `warnings`.

### 2.2 CAS ingestion
`portfolio_from_cas(cas_data, reference, valuation_date=None)` accepts either
casparser's dict output or an object with `model_dump()`/`dict()`. It keeps only
scheme identity, plan/option, dated transactions and unit balances. Investor
name, PAN, email, phone, address, folio and advisor codes are **discarded at the
boundary** and never enter any model, log or error message.

Mapping rule from CONTRACT.md: a CAS scheme maps to `scheme_id` by ISIN first,
then by normalised name alias.

Transaction kinds recognised: purchase, SIP, switch-in/out, dividend payout and
dividend reinvestment. Cash-flow sign is from the investor's point of view:
money paid in is negative, money received is positive.

### 2.3 Manual entry
`portfolio_from_manual(entries, reference, valuation_date=None)` takes 2–3
`ManualEntry` objects (fund name, optional ISIN/plan, units, optional NAV, and
optional dated purchases). Without dated purchases, XIRR/RET and DSC cannot be
computed and the `Result` says so — no proxy is invented.

### 2.4 Reference provider
`ReferenceData` (`src/fundface/engine/reference.py`) is the only data seam:
`plan_isins`, `holdings`, `latest_nav`, `nav_history`, `total_ter`,
`benchmark_nav_history`, `benchmark_ter`, `benchmark_scheme_id`.

`get_reference()` returns `ContractReference`, which calls the shared contract
loaders. Tests inject a fully synthetic `FakeReference` instead.

**Contract units matter:** holdings weights and TER arrive as percent in the
contract and are divided by 100 by the adapter. Plans/options arrive lower-case
and are title-cased.

## 3. Output (`Result`)

| Field | Meaning |
|---|---|
| `schema_version` | `"1.0"` |
| `as_of`, `source`, `n_schemes` | valuation date, input kind, mapped fund count |
| `unmapped_schemes` | schemes the engine could not join (public names/ISINs only) |
| `stats` | `DIV, RET, FEE, CON, DSC, RSK` — integers 0–99 or `null` |
| `overall`, `tier`, `archetype` | weighted rating, bronze/silver/gold/icon, label |
| `analytics` | all underlying numbers (XIRR, benchmark replay, overlap pairs, fee rows/projections, concentration, SIP metrics, volatility) |
| `warnings` | data-quality notes, e.g. neutral DIV for one fund |
| `data_needs` | smallest additions for stats that could not be computed |

Full machine-readable definition: **`docs/result.schema.json`** (generated from
`Result.model_json_schema()` via `fundface.engine.result_json_schema()`).

Finance definitions and every scoring formula are in **`docs/SCORING.md`**.

## 4. Privacy

1. Parse in memory only. No CAS file or parsed content is written to disk,
   logs, error messages or telemetry. The local script prints the *derived
   Result* only, after a PII scan.
2. `casparser` default backend; no mupdf extra (licensing risk for hosting).
3. Outputs contain no PAN, name, email, mobile, address or folio numbers.
   `fundface.engine.privacy.find_pii()` is a defensive scanner tested against
   the serialised Result.
4. All test portfolios are synthetic. Never commit a real CAS.

## 5. Usage

```python
from fundface.engine import analyze, get_reference
from fundface.engine.ingest import portfolio_from_manual, portfolio_from_cas
from fundface.engine.models import ManualEntry

ref = get_reference()
portfolio = portfolio_from_cas(cas_dict, ref, valuation_date=date(2026, 10, 31))
result = analyze(portfolio, ref)
print(result.stats, result.overall, result.tier, result.archetype)
```

Local real-CAS run (terminal only, nothing written):

```
set CAS_PASSWORD=...
py -3.12 scripts/run_local_cas.py path/to/cas.pdf
py -3.12 scripts/run_local_cas.py --manual     # synthetic demo
```

Pressure test (prints a Markdown table): `py -3.12 scripts/pressure_test.py`.
Tests: `py -3.12 -m pytest -q`.

## 6. Optional HTTP endpoint

`fundface.engine.api.create_app()` returns a FastAPI app with `POST /analyze`.
FastAPI is an optional extra (`pip install 'fundface[api]'`). The endpoint
rejects PII-like payloads, accepts only an already-reduced `Portfolio` (never a
CAS file), checks the response for PII, and keeps no request data after the
response.

## 7. Known gaps / verified vs assumed

- **Verified:** XIRR golden values and independent solver agreement; overlap
  symmetry/bounds; fee projection arithmetic; 12 synthetic portfolios; full
  end-to-end from a casparser-shaped dict; adapter reads real v1.0 fixtures.
- **Benchmark TER missing from Track A's v1.0 fixture:** the `ter` dataset has
  **no benchmark row**, so `benchmark_ter()` is `None` and
  `analytics.fees.excess_ter` / `excess_cost_inr` are `null` against real
  fixtures. FEE is **not** blocked: it is scored from absolute value-weighted
  TER with a documented 0.5%–3.0% anchor. Adding one benchmark row to
  `ter.parquet` would populate the excess-cost fields with no engine change.
- **Assumed:** contract weights are percent (the adapter divides by 100); the
  benchmark is the fund identified by `BENCHMARK` in the contract. Both are
  taken from the tagged contract, not guessed.
- **Not built:** frontend/card rendering (out of scope this run). The HTTP
  endpoint is optional; its test skips when the `api` extra is absent and passes
  under `uv run --extra api python -m pytest -q`.
