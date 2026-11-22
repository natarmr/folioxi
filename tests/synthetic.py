"""Deterministic, entirely synthetic reference data and portfolios.

No real CAS, no real investor, no real holdings values. This is the test double
for the contract access layer; the engine only ever sees it through ReferenceData.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from datetime import date, timedelta

from fundface.engine.ingest import portfolio_from_manual
from fundface.engine.models import (
    Holding,
    ManualEntry,
    NavPoint,
    PlanIsinEntry,
    Portfolio,
)

AS_OF = date(2026, 11, 22)

# A synthetic 30-stock universe. Two rows are foreign (non-INE ISIN, flagged).
INDUSTRIES = [
    "Financials", "Information Technology", "Healthcare", "Automobile",
    "Consumer Goods", "Energy", "Materials", "Construction",
]
STOCKS: list[tuple[str, str, str, bool]] = []
for i in range(58):
    isin = f"INE{i + 1:03d}A01{i:02d}"
    name = f"Stock {i + 1:02d}"
    industry = INDUSTRIES[i % len(INDUSTRIES)]
    STOCKS.append((isin, name, industry, False))
STOCKS.append(("US01111A101", "Foreign Tech A", "Information Technology", True))
STOCKS.append(("US02222B202", "Foreign Health B", "Healthcare", True))
BY_ISIN = {s[0]: s for s in STOCKS}
ALL_ISINS = [s[0] for s in STOCKS]


def _plan(sid, isin, name, plan="Direct", option="Growth", index=False):
    return PlanIsinEntry(
        scheme_id=sid, isins=[isin], aliases=[name], plan=plan,
        option=option, is_index=index,
    )


PLAN_ISINS = [
    _plan("FUND_A", "INF001A01", "Alpha Large Cap Fund"),
    _plan("FUND_B", "INF001B02", "Beta Large Cap Fund"),
    _plan("FUND_C", "INF001C03", "Gamma Flexi Cap Fund"),
    _plan("FUND_D", "INF001D04", "Delta Mid Cap Fund"),
    _plan("FUND_E", "INF001E05", "Epsilon Small Cap Fund"),
    _plan("INDEX_1", "INF002A01", "Alpha Nifty 50 Index Fund", index=True),
    _plan("INDEX_2", "INF002B02", "Beta Nifty 50 Index Fund", index=True),
    _plan("CONC_FUND", "INF003A01", "Zeta Concentrated Fund"),
    _plan("VOL_FUND", "INF004A01", "Eta Volatile Fund"),
    _plan("FUND_F", "INF001F06", "Zeta Large Cap Fund"),
    _plan("FUND_G", "INF001G07", "Eta Large Cap Fund"),
    _plan("FUND_H", "INF001H08", "Theta Large Cap Fund"),
    _plan("FUND_I", "INF001I09", "Iota Large Cap Fund"),
    _plan("FUND_J", "INF001J10", "Kappa Large Cap Fund"),
]

VOL_PROFILE = {
    "FUND_A": (0.12, 0.10), "FUND_B": (0.12, 0.10), "FUND_C": (0.14, 0.11),
    "FUND_D": (0.18, 0.12), "FUND_E": (0.23, 0.13),
    "INDEX_1": (0.11, 0.10), "INDEX_2": (0.11, 0.10),
    "CONC_FUND": (0.20, 0.10), "VOL_FUND": (0.38, 0.08),
    "FUND_F": (0.12, 0.10), "FUND_G": (0.12, 0.10),
    "FUND_H": (0.12, 0.10), "FUND_I": (0.12, 0.10), "FUND_J": (0.12, 0.10),
}

TER_BY_SCHEME = {
    "FUND_A": {"Direct": 0.010, "Regular": 0.021},
    "FUND_B": {"Direct": 0.011, "Regular": 0.022},
    "FUND_C": {"Direct": 0.012, "Regular": 0.023},
    "FUND_D": {"Direct": 0.014, "Regular": 0.025},
    "FUND_E": {"Direct": 0.017, "Regular": 0.028},
    "INDEX_1": {"Direct": 0.005, "Regular": 0.012},
    "INDEX_2": {"Direct": 0.006, "Regular": 0.013},
    "CONC_FUND": {"Direct": 0.015, "Regular": 0.026},
    "VOL_FUND": {"Direct": 0.016, "Regular": 0.027},
    "FUND_F": {"Direct": 0.011, "Regular": 0.022},
    "FUND_G": {"Direct": 0.011, "Regular": 0.022},
    "FUND_H": {"Direct": 0.011, "Regular": 0.022},
    "FUND_I": {"Direct": 0.011, "Regular": 0.022},
    "FUND_J": {"Direct": 0.011, "Regular": 0.022},
}
BENCH_TER = 0.006
NAV_LATEST = {e.scheme_id: 100.0 + i for i, e in enumerate(PLAN_ISINS)}


def _decay_weights(isins: Sequence[str], top: float = 0.07) -> dict[str, float]:
    """A realistic long tail: ~30 holdings, top weight ``top``, equity sum ~0.95."""
    raw = [1.0 / (i + 1) ** 0.75 for i in range(len(isins))]
    total = sum(raw)
    return {isin: 0.95 * w / total for isin, w in zip(isins, raw)}


def _holdings(isins: Sequence[str], weights: dict[str, float] | None = None) -> list[Holding]:
    weights = weights or _decay_weights(isins)
    out = []
    for isin in isins:
        _, name, industry, foreign = BY_ISIN[isin]
        out.append(Holding(isin=isin, name=name, industry=industry, weight=weights[isin], is_foreign=foreign))
    return out


def _rotated(offset: int, n: int = 22) -> list[str]:
    """A different ordering of the stock list -> partial overlap with other funds."""
    return [ALL_ISINS[(i + offset) % len(ALL_ISINS)] for i in range(n)]


# Large-cap clones (A, B, F..J) share one portfolio; mid/small/index differ.
W_LARGE = _decay_weights(ALL_ISINS[:24])
FOREIGN = [ALL_ISINS[58], ALL_ISINS[59]]
HOLDINGS = {
    "FUND_A": _holdings(ALL_ISINS[:24], W_LARGE),
    "FUND_B": _holdings(ALL_ISINS[:24], W_LARGE),
    "FUND_C": _holdings(ALL_ISINS[24:42]),
    "FUND_D": _holdings(ALL_ISINS[30:48]),
    "FUND_E": _holdings(ALL_ISINS[42:58] + FOREIGN),
    "INDEX_1": _holdings(ALL_ISINS, {i: 0.95 / len(ALL_ISINS) for i in ALL_ISINS}),
    "INDEX_2": _holdings(ALL_ISINS, {i: 0.95 / len(ALL_ISINS) for i in ALL_ISINS}),
    "CONC_FUND": _holdings(
        ALL_ISINS[:8],
        {ALL_ISINS[0]: 0.25, ALL_ISINS[1]: 0.20, ALL_ISINS[2]: 0.16,
         ALL_ISINS[3]: 0.12, ALL_ISINS[4]: 0.09, ALL_ISINS[5]: 0.06,
         ALL_ISINS[6]: 0.04, ALL_ISINS[7]: 0.03},
    ),
    "VOL_FUND": _holdings(
        [ALL_ISINS[0], ALL_ISINS[1], ALL_ISINS[4], FOREIGN[0], FOREIGN[1]],
        {ALL_ISINS[0]: 0.30, ALL_ISINS[1]: 0.20, ALL_ISINS[4]: 0.15,
         FOREIGN[0]: 0.18, FOREIGN[1]: 0.12},
    ),
}
for _sid in ("FUND_F", "FUND_G", "FUND_H", "FUND_I", "FUND_J"):
    HOLDINGS[_sid] = _holdings(ALL_ISINS[:24], W_LARGE)


class FakeReference:
    """A deterministic in-memory ReferenceData test double."""

    def plan_isins(self):
        return PLAN_ISINS

    def holdings(self, scheme_id):
        return HOLDINGS.get(scheme_id, [])

    def latest_nav(self, scheme_ids):
        return {sid: NAV_LATEST[sid] for sid in scheme_ids if sid in NAV_LATEST}

    def nav_history(self, scheme_id, start, end):
        vol, drift = VOL_PROFILE.get(scheme_id, (0.12, 0.10))
        return _nav_series(start, end, vol, drift, seed=_seed(scheme_id))

    def total_ter(self, scheme_id, plan):
        return TER_BY_SCHEME.get(scheme_id, {}).get(plan or "Direct")

    def benchmark_nav_history(self, start, end):
        return _nav_series(start, end, 0.05, 0.12, seed="BENCHMARK")

    def benchmark_ter(self):
        return BENCH_TER

    def benchmark_scheme_id(self):
        return "BENCH"


def _seed(text: str) -> int:
    return sum(ord(c) * (i + 1) for i, c in enumerate(text))


def _nav_series(start: date, end: date, vol: float, drift: float, seed: str) -> list[NavPoint]:
    rng = random.Random(seed)
    points = []
    nav = 100.0
    day = start
    step = 252
    while day <= end:
        if day.weekday() < 5:
            z = rng.gauss(0.0, 1.0)
            nav *= math.exp((drift - 0.5 * vol * vol) / step + vol / math.sqrt(step) * z)
            points.append(NavPoint(date=day, nav=round(nav, 4)))
        day += timedelta(days=1)
    return points


def monthly_sips(
    scheme_id: str,
    count: int,
    amount: float,
    start: date,
    kind: str = "sip",
    nav: float = 100.0,
    every_months: int = 1,
) -> list[dict]:
    """Produce ``count`` purchases spaced ``every_months`` months apart."""
    out = []
    for i in range(count):
        month = start.month - 1 + i * every_months
        year = start.year + month // 12
        month = month % 12 + 1
        day = min(start.day, 28)
        out.append(
            {"date": date(year, month, day), "amount": amount, "kind": kind,
             "units": amount / nav, "price": nav}
        )
    return out


def manual_portfolio(
    specs: Sequence[tuple[str, float | None, list[dict], str | None]],
    as_of: date = AS_OF,
) -> Portfolio:
    """Build a Portfolio from (scheme_id, units, purchases, plan) tuples."""
    entries = []
    for scheme_id, units, purchases, plan in specs:
        name = next(e.aliases[0] for e in PLAN_ISINS if e.scheme_id == scheme_id)
        isin = next(e.isins[0] for e in PLAN_ISINS if e.scheme_id == scheme_id)
        if units is None:
            units = sum(
                p.get("amount", 0.0) / p.get("price", p.get("nav", 1.0))
                for p in purchases
            )
        entries.append(
            ManualEntry(
                scheme_name=name, isin=isin, plan=plan or "Direct",
                units=units, nav=NAV_LATEST[scheme_id], purchases=purchases,
            )
        )
    return portfolio_from_manual(entries, FakeReference(), valuation_date=as_of)
