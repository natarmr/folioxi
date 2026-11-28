<div align="center">

🃏

# FolioXI

**your mutual fund portfolio, rated out of 99** 🃏

![Turn any CAS into a player card, scored live in your browser, no upload required](https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=600&size=20&duration=2600&pause=800&color=39D353&center=true&vCenter=true&width=680&height=42&lines=Turn+any+CAS+into+a+player+card.;Six+stats+from+your+real+holdings.;Live+at+folioxi.ramratan.in.;No+upload.+No+account.+Just+your+browser.)

<br/>

[![Live site](https://img.shields.io/badge/LIVE-folioxi.ramratan.in-39D353?style=for-the-badge)](https://folioxi.ramratan.in/)
[![Card design preview](https://img.shields.io/badge/CARD-preview-F3D688?style=for-the-badge)](web/card-preview.html)

[Open FolioXI](https://folioxi.ramratan.in/) · [Design preview](web/card-preview.html) · [Methodology & scoring rules](docs/SCORING.md)

</div>

<br/>

## 🃏 Try it

Open **[folioxi.ramratan.in](https://folioxi.ramratan.in/)**, drop in a CAS
statement (the consolidated statement your AMC/CAMS emails you), enter the CAS
password, and get a card. The PDF is read and parsed in your browser — it is
never uploaded, and nothing is stored. No account, no login.

The **SCOUT SAMPLE** button renders a synthetic, PII-free card without a PDF.

To run the same app locally:

```powershell
cd web
npm install
npm run dev          # http://127.0.0.1:3000
```

|  |  |
| --- | --- |
| `web/` (Next.js) | browser-only intake, parsing, scoring and card render |
| `web/card-preview.html` | dependency-free design preview, opens from `file://` |
| `scripts/analyze_cas_reports.py` | local Python oracle and PII-scanned Markdown/JSON reports |
| `data/curated/<month>/` | frozen public contract datasets that feed the scoring |

## ⚙️ How the scoring works

Six signals from a CAS statement and public fund disclosures, each mapped to a
card stat. No surveys, no self-reporting, no broker login — just your holdings,
your dated cash flows, and the funds' published data.

|  | Stat | Computed from |
| --- | --- | --- |
| **DIV** | Diversification | Overlap between your funds and duplicated stock exposures (matched by ISIN) |
| **RET** | Return vs benchmark | Your money-weighted return (XIRR) against the same cash flows replayed into a Nifty 50 index fund |
| **FEE** | Annual fee drag | Value-weighted **Total TER** of the plans you actually hold |
| **CON** | Concentration | Top-10 stock exposure and largest sector bucket |
| **DSC** | SIP discipline | How consistently and regularly your recurring purchases actually happened |
| **RSK** | Risk / volatility | Annualised volatility of today's basket valued on 365 days of NAV history |

Every stat is an integer **0–99 where higher is healthier**, and a stat can be
`null` when the data for it does not exist. We say so and name the smallest data
addition instead of inventing a proxy. A holdings-only CDSL/NSDL statement, for
example, leaves RET blank and scores DSC as 0 because it has no dated SIP tape.
These are portfolio-health signals, not buy/sell advice.

Your **overall** is the headline. The weights are fixed:

```
overall = round( (0.15·DIV + 0.20·RET + 0.15·FEE + 0.15·CON + 0.15·DSC + 0.20·RSK)
                 / sum(weights of available stats) )
```

Missing stats are dropped and the remaining weights are renormalised; the card
tells you how many of the six made it into the rating.

### The card's finish

The UI assigns the card's finish from the overall band:

<div align="center">

![Silver](https://img.shields.io/badge/SILVER-below_60-AAB2BD?style=flat-square&labelColor=262B33)
![Gold](https://img.shields.io/badge/GOLD-60--69-E6B422?style=flat-square&labelColor=3A2806)
![Crimson](https://img.shields.io/badge/CRIMSON-70--79-D41111?style=flat-square&labelColor=2A0A0A)
![Icon](https://img.shields.io/badge/ICON-80--90-F3D688?style=flat-square&labelColor=2A145)
![Blue](https://img.shields.io/badge/BLUE-91%2B-1E78D6?style=flat-square&labelColor=0A1A3A)

</div>

The card also carries an archetype label read from the shape of your scores — a
description, not a recommendation. The full rulebook, every formula and the
glossary are on the site's `/methodology` page and in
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
- **Zero open holdings** show blank stats, `No Open Holdings` and an overall of
  0 rather than a made-up score.

## 🔒 Privacy, by construction

- The CAS PDF is read by `pdf.js` in your browser. **No PDF is uploaded**, and
  there is no account, database, login or storage.
- The password exists only in the tab's component state and is cleared after a
  successful parse.
- Fund identifiers, dated amounts and derived analytics enter the result;
  investor name, PAN, email, phone and folio never do.
- `safeResult()` runs a PII gate before paint — a hit refuses to render. The
  Python reporter applies the same rule before writing any file.
- Run `npm run check:privacy` in `web/`; it exits non-zero if a POST path,
  storage API, cookie access or telemetry beacon reappears in the web app.

## 🧱 Under the hood

**Browser card:** Next.js · TypeScript · pdf.js · WebGL/canvas foil rendering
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
and [docs/AUTO_REFRESH.md](docs/AUTO_REFRESH.md) for the rest.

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
- [Automatic refresh](docs/AUTO_REFRESH.md) — daily GitHub Actions job and the one-time Pages setup
- [EDA report](docs/EDA_REPORT.md) — findings from the data exploration
- [Devlog](devlog/README.md) — build notes, written as I go

<div align="center">

**Built with** Next.js · TypeScript · pdf.js · Python · pandas

[Live site](https://folioxi.ramratan.in/) · [Local setup](web/README.md)

</div>
