# Architecture (high level)

Nothing below the "reference data" branch is built in this run. This is a map, not a
build spec.

## Two data planes

**A. Live, per-user (client-only, zero storage)**

```
CAS PDF (user's device)
   -> browser parser (PDF text extraction, in memory)
   -> list of schemes: {scheme name, ISIN, plan, option, units, cost, dates}
   -> manual entry mode produces the same structure without a PDF
   -> stat computation (pure functions, in browser)
   -> card renderer (SVG/canvas, original art)
   -> shareable image / link
```

No network call carries a CAS file or a holding. The card link encodes only a
non-identifying stat payload (or is generated locally), never raw holdings.

**B. Reference data (built offline, refreshed monthly, shipped as static data)**

```
AMC equity portfolio disclosures (monthly .xls/.xlsx)
   -> ingest (polite downloader, manifest, cache)
   -> parsers (one per AMC format -> canonical holdings rows)
   -> canonical holdings store: scheme_id, stock ISIN, weight, sector, as_of_month
   -> derived aggregates: per-fund concentration, overlap matrix inputs, universe list
AMFI NAVAll.txt (daily)         -> scheme code / ISIN / plan / option mapping
AMFI TER (monthly)             -> base TER + brokerage + transaction + statutory -> fee input
   -> all shipped to the client as a static bundle (no user-specific queries)
```

## Components

| Component | Responsibility | Where |
|---|---|---|
| `ingest/` | Downloader with clear User-Agent, rate limit, cache, manifest | offline tooling |
| `parsers/` | AMC-format-specific workbook -> canonical rows | offline tooling |
| `eda/` | Reproducible exploration, validation, smoke test | offline tooling (this run) |
| Canonical data | Versioned static dataset of holdings + fund metadata | shipped to client |
| CAS parser | In-memory PDF -> scheme list | browser (later) |
| Stat engine | Pure functions: overlap, XIRR, fee drag, concentration, SIP, risk | browser (later) |
| Card renderer | Six stats + archetype -> shareable SVG/canvas | browser (later) |

## Data flow for the key join

A CAS identifies a scheme by its **own** ISIN (`INF...`) plus plan/option. A holdings
disclosure identifies it by **name**. `NAVAll.txt` is the bridge: it lists scheme code,
ISIN(s), name, plan and option. Direct vs Regular and Growth vs IDCW share one
underlying portfolio, so the join should collapse to an underlying-fund identity before
it reaches holdings. This join is the main technical risk and is measured in
`docs/EDA_REPORT.md`.
