# Scoring (Track B engine)

**Status:** proposed for review. Every number on the card is produced by
`src/fundface/engine/scoring.py` from the definitions below. These are *portfolio
health stats*, not a verdict, and never buy/sell advice.

All six stats are integers 0–99 where **higher is healthier**. A stat can be
`null` when the data needed for it does not exist; we say so and name the
smallest data addition instead of inventing a proxy.

---

## 1. Plain-language finance primer

These are the only finance ideas the scoring relies on.

- **NAV (net asset value)** — the price of one unit of a mutual fund, published
  daily. Closing units × latest NAV = what your holding is worth today.
- **Weight** — the fraction of a fund's money invested in one stock. A weight of
  0.03 means 3% of the fund. Contract weights arrive as percent and the adapter
  divides by 100.
- **XIRR (money-weighted annualised return)** — if you add and remove money on
  different dates, "profit ÷ money in" is misleading because early money had
  more time to work. XIRR finds the one annual rate that makes all your dated
  cash flows add up to zero. It describes *your* timing, not a market forecast.
- **Benchmark** — a yardstick. We use a Nifty 50 **index fund** (an actual fund
  that tracks the 50 largest Indian listed companies), not the bare index. An
  index fund is investable but is not the index: it charges a fee and has small
  *tracking error* (it does not reproduce the index perfectly). We replay your
  exact cash flows into this fund's NAV history so the comparison uses the same
  timing.
- **TER (total expense ratio)** — the yearly slice of a fund's assets that pays
  for management and running costs. Since the 2026 AMFI restructure the
  disclosed *Total* TER includes base fee + brokerage + transaction cost +
  statutory levies. A **Direct** plan (bought without an intermediary) is usually
  about 1 percentage point cheaper than the **Regular** plan of the same fund.
- **Overlap** — when two funds own the same stocks. We identify a stock by its
  **ISIN** (a 12-character security identifier), because the same company is
  spelled many different ways in fund disclosures.
- **Concentration** — how much of the money sits in a few stocks or one sector.
- **SIP (systematic investment plan)** — an automatic recurring purchase, e.g.
  ₹1,000 on the 15th of every month.
- **Volatility** — how much a value bounces around. We use the annualised
  standard deviation of daily portfolio returns.

---

## 2. Inputs and exact definitions

### 2.1 Portfolio value
For each mapped scheme: `value = closing_units × latest NAV`. Unmapped schemes
are reported in `unmapped_schemes` and contribute nothing (never silently
dropped). If the whole portfolio has zero value, all six card stats are blank
and the archetype is `No Open Holdings`.

### 2.2 Overlap → DIV input
Let fund `f` have value share `s_f = value_f / total_value` and stock weight
`w_{f,x}` (a fraction of that fund's NAV).

- **Pairwise overlap** of funds A and B = `Σ_x min(w_A,x, w_B,x)` over stocks
  held by both. Range 0 (nothing shared) to ~1 (one fund contained in the other).
- **Aggregate exposure** of stock x = `Σ_f s_f × w_{f,x}`. It is the fraction of
  the investor's total money that ends up in that company.
- A stock is **duplicated** when `fund_count ≥ 2` funds hold it.
- `duplicated_share = Σ_{duplicated x} exposure_x / Σ_{all x} exposure_x`.
  The denominator is the equity-exposed part of the portfolio (the disclosures'
  equity weights sum to ~0.95, not 1), so this is the share of *stock money*
  sitting in duplicated names.
- Foreign holdings are included, per the project decision.

Reported: all pairs, mean and max pairwise overlap, duplicated share, top 10
duplicated stocks (ISIN, name, exposure, fund count).

### 2.3 XIRR and benchmark → RET input
Investor cash flows are negative for purchases/SIPs/switch-ins/dividend
reinvestments and positive for redemptions/switch-outs/dividend payouts. A final
positive flow is the current holding value. XIRR is solved by grid-bracketing
plus bisection, cross-checked against an independent Newton solver.

Benchmark replay: each negative flow *buys* benchmark units at that day's NAV,
each positive flow *sells* them (lazy NAV lookup: most recent NAV on or before
the flow date). The remaining units are valued at the last NAV and become the
terminal flow. If a sale exceeds units held, the balance may go negative — a
documented simplification that means "borrow the benchmark at that NAV".

`excess_return = portfolio_xirr − benchmark_xirr`.

### 2.4 Fee drag → FEE input
For each scheme we take the **Total TER of the held plan** (converted from
percent to a fraction) and compute:

- `weighted_ter = Σ(value_f × TER_f) / Σ(value_f)` (schemes without a TER row are
  excluded and flagged),
- `annual_cost_inr = Σ(value_f × TER_f)`,
- `excess_ter = weighted_ter − benchmark_ter`, **when the benchmark TER is
  available**, and `excess_cost_inr = excess_ter × total_value`.

Since contract change 1.0.1 the `ter` dataset includes the benchmark fund's
published TER, so the excess-cost analytic is available against real data and
fixtures. The FEE *stat* is still scored from the absolute `weighted_ter`
(below) by product decision; the benchmark comparison remains an analytic, not
a precondition.

Projection (explicit assumption, **not a forecast**): with 0% gross return and
no further investments, `n-year cost = total_value × (1 − (1 − TER)^n)`. We
show 10 and 20 years. No return is guessed.

### 2.5 Concentration → CON input
Using aggregate exposure from 2.2:

- `top10_share = (10 largest stock exposures) / total exposure`,
- `top_sector_share` = largest bucket of `industry` values (missing industries
  become `Unclassified`),
- `foreign_share` = exposure of rows flagged `is_foreign`, reported separately
  and **also** kept in their industry bucket so international exposure is never
  hidden,
- `hhi = Σ (share_x)^2` (a diversity index; higher means more concentrated).

### 2.6 SIP discipline → DSC input
A recurring purchase is a transaction tagged `sip` in the parsed tape.

- `active_months` = distinct calendar months with ≥1 SIP.
- `span_months` = calendar months from the first SIP to the valuation date,
  inclusive.
- `continuity = active_months / span_months`.
- `regularity = clamp(1 − (stdev/mean of gaps between consecutive SIPs)/0.5, 0, 1)`.
  A steady monthly SIP has a tiny coefficient of variation and scores near 1.

If there are no SIPs, DSC is 0 and the Result says the smallest data addition is
an explicit `is_sip` flag on each parsed transaction (CAS descriptions do not
always say "SIP"). With fewer than two gaps, regularity is 0 and flagged.

### 2.7 Volatility → RSK input
Hold **today's units constant** and value them every day with each scheme's
daily NAV over the trailing 365 days. Align schemes on common dates, compute
daily portfolio returns, then `annualized_vol = stdev(daily returns) × √252`.

This is a *current basket at constant weights* volatility, not the volatility of
the investor's real historical account: past SIPs, switches and redemptions
changed units over time and that account-level unit history is not in the
reference bundle. If NAV history is missing, RSK is `null` and the smallest data
addition is a daily NAV series per scheme for the trailing 365 days.

---

## 3. Stat formulas (0–99)

`clamp(x) = max(1, min(99, round(x)))`.

| Stat | Formula | Notes |
|---|---|---|
| **DIV** | 1 fund → `60`; else `clamp(99 × (1 − (0.5·mean_pairwise + 0.5·duplicated_share)))` | Single fund is neutral because overlap needs 2+ funds. |
| **RET** | `null` if XIRR missing; else `clamp(50 + 490·excess_return)` | ±1 percentage point of annual excess ≈ ∓5 points. |
| **FEE** | `null` if no TER data; else `clamp(99 − 4000·max(weighted_ter − 0.005, 0))` | 0.5% TER → 99; 3.0% TER → 1. Each extra 1 pp costs 40 points. |
| **CON** | `null` if no holdings; else `clamp(99 × (1 − (0.6·top10_share + 0.4·top_sector_share)))` | Foreign is reported but not penalised by itself. |
| **DSC** | 0 SIPs → `0`; else `clamp(99 × (0.6·continuity + 0.4·regularity))` | Brand-new SIPs score low on continuity by design. |
| **RSK** | `null` if no NAV history; else `clamp(99 − 490·max(0, vol − 0.10))` | 10% vol → 99 (calm); 30% vol → 1 (wild). |

### Overall rating
Weights: `DIV 0.15, RET 0.20, FEE 0.15, CON 0.15, DSC 0.15, RSK 0.20`
(sum = 1). Missing stats are dropped and the remaining weights renormalised;
the Result says how many of six were used.

`overall = round(Σ w_i × stat_i / Σ w_i available)`.

### Tiers
| Tier | Overall |
|---|---|
| bronze | 0–39 |
| silver | 40–59 |
| gold | 60–79 |
| icon | 80–99 |

### Archetypes (first match wins, in this order)
1. **The All-Rounder** — all six stats present, all ≥ 60, overall ≥ 75.
2. **The Overlapper** — DIV < 40 and ≥ 3 funds.
3. **Index Hugger** — ≥ 50% of mapped schemes are index funds.
4. **The Rollercoaster** — RSK < 40.
5. **The Concentrator** — CON < 40.
6. **The Fee Payer** — FEE < 60.
7. **The Underperformer** — RET < 40.
8. **SIP Machine** — DSC ≥ 85.
9. **The Mixed Bag** — anything else.

---

## 4. Judgment calls (please review these)

1. **Single fund → DIV 60, not 99.** Overlap is undefined with one fund; a
   neutral score avoids rewarding an empty comparison.
2. **RET/FEE slopes are different (490 vs 4000).** Returns are noisy, so ±10 pp
   of excess moves the score ~49 points. Fees are certain, so 1 pp above the
   0.5% anchor moves 40 points. A typical Regular plan (~2.1%) scores ~33; a
   cheap Direct plan (~0.7%) scores ~91.
3. **FEE is scored on absolute weighted TER**, not relative to the benchmark.
   This is kept for v1 because "your funds cost X% a year" is easier to explain.
   Contract change 1.0.1 now supplies the benchmark's published TER, so the
   relative comparison *is* reported in `analytics.fees` against real data too,
   alongside the rupee cost and 10/20-year projections. The stat itself stays
   absolute for v1 by decision, not by data necessity.
4. **CON ignores a single large sector only through `top_sector_share` (40%).**
   Top-10 is weighted 60%. Foreign exposure is reported but not penalised.
5. **RSK assumes constant current weights** and a 10% "calm" threshold.
   This is a limitation of available data, not a proxy for historical risk.
6. **Archetype priority puts overall health first** (All-Rounder beats Index
   Hugger). A healthy all-index portfolio is therefore labelled All-Rounder,
   but the `composition` field on `Result` still says `index_only` (or
   `index_majority`), so the card can show the composition signal without
   losing the health signal. Index Hugger remains the archetype only when a
   lower score elsewhere prevents All-Rounder.
7. **Two holdings of the same scheme are merged** before overlap. Two
   *different* schemes with identical portfolios still register as full overlap.
8. **Zero-value portfolios get blank stats.** Realised XIRR stays in the
   analytics section for transparency.

### Odd results found while pressure-testing, and what we did
- **First run gave DIV 21 for a "good" portfolio** because the synthetic mid-cap
  funds were identical. Fixed the fixture (distinct stock subsets), not the
  formula — the formula was correctly reporting real duplication.
- **RET was pinned at 1 or 99** because synthetic purchase prices made returns
  extreme. Re-centred the synthetic buy prices; the clamp remains intentional.
- **FEE was 83 for two Regular plans** with the original 1000 slope. Raised the
  slope to 3000, then to 4000 with an absolute-TER anchor so a typical Regular
  plan lands near 33. Kept as a product decision after the benchmark TER row was added in 1.0.1.
- **"SIP Machine" swallowed every archetype** when it was checked early. Moved
  it near the end of the priority list.
- **A fully redeemed portfolio scored gold.** Now produces blank stats and
  `No Open Holdings`.

---

## 5. Pressure test — 12 synthetic portfolios

Run `py -3.12 scripts/pressure_test.py`. All data is invented; no real CAS is
used or committed. These results are from the committed code at this revision.

| portfolio | DIV | RET | FEE | CON | DSC | RSK | overall | tier | archetype |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| good_diversified | 70 | 99 | 66 | 67 | 92 | 99 | 84 | icon | The All-Rounder |
| bad_overlapper (8 near-identical large caps) | 20 | 99 | 75 | 53 | 92 | 99 | 76 | gold | The Overlapper |
| brand_new_sip (1 installment) | 60 | 56 | 79 | 49 | 59 | 86 | 65 | gold | The Mixed Bag |
| heavy_redemptions | 60 | 1 | 79 | 49 | 97 | 86 | 60 | gold | The Underperformer |
| single_index | 60 | 99 | 99 | 83 | 92 | 97 | 89 | icon | The All-Rounder |
| only_index_funds | 2 | 99 | 97 | 83 | 92 | 99 | 81 | icon | Index Hugger |
| single_fund | 60 | 52 | 79 | 49 | 92 | 86 | 70 | gold | SIP Machine |
| concentrated | 60 | 99 | 59 | 29 | 92 | 48 | 65 | gold | The Concentrator |
| high_fee (Regular plans) | 2 | 67 | 33 | 49 | 92 | 99 | 60 | gold | The Fee Payer |
| volatile | 60 | 99 | 55 | 24 | 92 | 1 | 55 | silver | The Rollercoaster |
| unmapped_scheme | — | — | — | — | — | — | 0 | bronze | No Open Holdings |
| zero_value | — | — | — | — | — | — | 0 | bronze | No Open Holdings |

**Reading the table.** The diversified portfolio beats the 8-fund overlapper
on DIV (70 vs 20); two identical index funds score DIV 2; the volatile fund gets
RSK 1; the concentrated fund gets CON 29; the Regular-plan portfolio gets FEE 33;
a brand-new SIP gets DSC 59; heavy redemptions get RET 1. Single-fund cases show
DIV 60 by design. The two empty portfolios are flagged rather than scored.

### Former data gap, now closed
The v1.0 `ter` dataset originally had no benchmark row. Contract change 1.0.1
adds the benchmark's Direct and Regular TER rows, so `benchmark_ter()` resolves
and the **excess-cost-vs-benchmark analytic** now appears in real reports. The
FEE stat stays on absolute value-weighted TER for v1 by product decision; the
synthetic provider still supplies its own benchmark TER so that arithmetic is
tested independently of the curated data.
