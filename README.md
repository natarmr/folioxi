<div align="center">

🃏

# FolioXI

**your mutual fund portfolio, rated out of 99** 🃏

![Turn any CAS into a player card, scored locally, self-hostable anywhere](https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=600&size=20&duration=2600&pause=800&color=39D353&center=true&vCenter=true&width=680&height=42&lines=Turn+any+CAS+into+a+player+card.;Six+stats+from+your+real+holdings.;No+upload.+No+account.+Just+your+browser.)

<br/>

[![Card design preview](https://img.shields.io/badge/CARD-preview-F3D688?style=for-the-badge)](web/card-preview.html)

[Design preview](web/card-preview.html) · [Methodology & scoring rules](docs/SCORING.md)

</div>

<br/>

## 🃏 Try it

There is no hosted service — FolioXI runs on your machine. Pick up a CAS
statement (the consolidated statement your AMC/CAMS emails you), drop it into
the browser, and get a card. The PDF is read and parsed locally; nothing is
uploaded and nothing is stored.

```powershell
cd web
npm install
npm run dev          # http://127.0.0.1:3000
```

The **SCOUT SAMPLE** button renders a synthetic, PII-free card without a PDF.
For the full methodology — including what we *cannot* calculate — read
[docs/SCORING.md](docs/SCORING.md).

|  |  |
| --- | --- |
| `web/` (Next.js) | browser-only intake, parsing, scoring and card render |
| `web/card-preview.html` | dependency-free design preview, opens from `file://` |
| `scripts/analyze_cas_reports.py` | local Python oracle and PII-scanned Markdown/JSON reports |
| `data/curated/<month>/` | frozen public contract datasets that feed the scoring |

## ⚙️ How the scouting works

Six signals from a CAS statement and public fund disclosures, each mapped to a
card stat. No surveys, no self-reporting, no broker login — just your holdings,
your dated cash flows, and the funds' published data.

|  | Stat | Scouted from |
| --- | --- | --- |
| **DIV** | Diversification | Overlap between your funds and duplicated stock exposures (matched by ISIN) |
| **RET** | Returns | Your money-weighted return (XIRR) against the same cash flows replayed into a Nifty 50 index fund |
| **FEE** | Fees | Value-weighted **Total TER** of the plans you actually hold |
| **CON** | Concentration | Top-10 stock exposure and largest sector bucket |
| **DSC** | SIP discipline | How consistently and regularly your recurring purchases actually happened |
| **RSK** | Risk | Annualised volatility of today's basket valued on 365 days of NAV history |

Every stat is an integer **0–99 where higher is healthier**, and a stat can be
`null` when the data for it does not exist. We say so and name the smallest data
addition instead of inventing a proxy — a holdings-only CDSL/NSDL statement
leaves RET and DSC blank, for example. These are portfolio-health signals, not
buy/sell advice.

Your **overall** is the headline. The weights are fixed:

```
overall = round( (0.15·DIV + 0.20·RET + 0.15·FEE + 0.15·CON + 0.15·DSC + 0.20·RSK)
                 / sum(weights of available stats) )
```

Missing stats are dropped and the remaining weights are renormalised; the card
tells you how many of the six made it into the rating.

Every card walks out in a finish:

<div align="center">

![Bronze](https://img.shields.io/badge/BRONZE-0--39-CD7F32?style=flat-square&labelColor=2A1A0C)
![Silver](https://img.shields.io/badge/SILVER-40--59-AAB2BD?style=flat-square&labelColor=262B33)
![Gold](https://img.shields.io/badge/GOLD-60--79-E6B422?style=flat-square&labelColor=3A2806)
![Icon](https://img.shields.io/badge/ICON-80--99-F3D688?style=flat-square&labelColor=2A145)

</div>

Your **archetype** is read from the shape of your stats, not from a quiz:

| Archetype | Earned when |
| --- | --- |
| **The All-Rounder** | All six stats present, all ≥ 60, overall ≥ 75 |
| **The Overlapper** | DIV < 40 and at least 3 funds |
| **Index Hugger** | At least half your mapped schemes are index funds |
| **The Rollercoaster** | RSK < 40 |
| **The Concentrator** | CON < 40 |
| **The Fee Payer** | FEE < 60 |
| **The Underperformer** | RET < 40 |
| **SIP Machine** | DSC ≥ 85 |
| **The Mixed Bag** | Anything else |

### The rulebook

The exact formulas, thresholds and judgment calls live in
[docs/SCORING.md](docs/SCORING.md). A few worth knowing up front:

- **DIV is neutral for a single fund (60)** — overlap needs two funds to mean
  anything, so an empty comparison earns neither a penalty nor a prize.
- **RET is centred on zero excess return** — ±1 percentage point a year moves
  the stat about 5 points. It describes your timing, not a market forecast.
- **FEE is scored on absolute TER** — a cheap Direct plan lands near 99; a
  typical Regular plan near 33. The benchmark comparison is reported as an
  analytic, but it does not set the stat.
- **RSK holds today's units constant** — it is the volatility of your current
  basket, not the risk of your historical account. The card says so.
- **Zero open holdings** give blank stats and `No Open Holdings`, never a
  flattering bronze rating.

## 🔒 Privacy, by construction

- The CAS PDF is read by `pdf.js` in your browser. **No PDF is uploaded**, and
  there is no account, database, login or storage.
- The password exists only in the tab's component state and is cleared after a
  successful parse.
- Fund identifiers, dated amounts and derived analytics enter the result;
  investor name, PAN, email, phone and folio never do.
- `safeResult()` runs a PII gate before paint — a hit refuses to render. The
  Python reporter applies the same rule before writing any file.
- `npm run check:privacy` fails the build if a PDF-upload POST, storage API,
  cookie access or telemetry beacon reappears in the web app.

## 🧱 Under the hood

**Browser card:** Next.js · TypeScript · pdf.js · HTML canvas foil rendering
**Python oracle:** `fundface.engine` · pandas · pyarrow · casparser · pytest
**Data:** frozen v1 contract, monthly pipeline over five target AMCs, public
AMFI disclosures and NAV history. No personal CAS data is ever fetched or
committed to this repo.

```bash
uv sync --frozen        # Python environment
uv run pytest           # full suite (fixtures; ~100 s)
uv run pipeline run --month 2026-10
```

For the real curated bundle, set `DATA_ROOT` to the **month parent** directory
(`data/curated`), never to a month itself. See [web/README.md](web/README.md)
and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the rest.

## 📚 Docs

- [Scope](docs/SCOPE.md) — what v1 includes, plus the locked v2 scope
- [v2 plan](docs/V2_PLAN.md) — phases, gates and the in-browser parsing spike
- [v2 contract proposals](docs/V2_CONTRACT_PROPOSALS.md) — additive 1.x only, awaiting owner approval
- [Architecture](docs/ARCHITECTURE.md) — intended components and data flow
- [Contract](docs/CONTRACT.md) — dataset shapes and change rules
- [Data sources](docs/DATA_SOURCES.md) — where data comes from, licences, caveats
- [Decisions](docs/DECISIONS.md) — running decision log
- [Scoring](docs/SCORING.md) / [Engine](docs/ENGINE.md) — stats and API
- [Deployment](docs/DEPLOYMENT.md) — static card, data refresh, CI caveats
- [Automatic refresh](docs/AUTO_REFRESH.md) — daily GitHub Actions job and the one-time GitHub/Pages setup
- The site is 100% static: no backend, no download buttons, no laptop required.
- [EDA report](docs/EDA_REPORT.md) — findings from the data exploration
- [Devlog](devlog/README.md) — build notes, written as I go

<div align="center">

**Built with** Next.js · TypeScript · pdf.js · Python · pandas

[Local by default](web/README.md) · no hosted service yet — self-host it today

</div>
