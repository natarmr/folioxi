"""Transparent 0-99 scoring. Every card number is produced here.

See docs/SCORING.md for the plain-language rationale and the list of judgment
calls. This module is intentionally just arithmetic -- no data access, no I/O.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .benchmark import BenchmarkResult
from .concentration import ConcentrationResult
from .discipline import DisciplineResult
from .fees import FeeResult
from .models import Portfolio
from .overlap import OverlapResult
from .volatility import VolatilityResult

WEIGHTS = {
    "DIV": 0.15,
    "RET": 0.20,
    "FEE": 0.15,
    "CON": 0.15,
    "DSC": 0.15,
    "RSK": 0.20,
}

# FEE anchors: 0.5% TER scores 99, 3.0% TER scores 1 (linear, slope 4000).
# The stat is deliberately absolute for v1 by product decision, even though
# contract change 1.0.1 now supplies the benchmark TER. The excess-vs-benchmark
# rupees are reported whenever the provider can supply that fee.
FEE_FLOOR_TER = 0.005
FEE_SLOPE = 4000.0


class Stats(BaseModel):
    model_config = ConfigDict(frozen=True)

    DIV: int | None = None
    RET: int | None = None
    FEE: int | None = None
    CON: int | None = None
    DSC: int | None = None
    RSK: int | None = None


class Rating(BaseModel):
    model_config = ConfigDict(frozen=True)

    overall: int
    tier: str
    archetype: str
    notes: list[str] = Field(default_factory=list)


def _score(value: float) -> int:
    return int(max(1, min(99, round(value))))


def score_stats(
    *,
    portfolio: Portfolio,
    overlap: OverlapResult,
    excess_return: float | None,
    fees: FeeResult,
    concentration: ConcentrationResult,
    discipline: DisciplineResult,
    volatility: VolatilityResult,
) -> tuple[Stats, Rating, list[str]]:
    """Map analytics to six 0-99 stats, an overall rating and an archetype.

    Returns ``(stats, rating, data_needs)``. ``data_needs`` lists the smallest
    data additions that would make an unavailable stat computable -- we never
    substitute a proxy silently.
    """
    notes: list[str] = []
    needs: list[str] = []

    # DIV -- lower overlap is healthier. Half weight on pairwise fund similarity,
    # half on the share of money sitting in stocks held by 2+ funds.
    if overlap.n_funds < 2:
        div = 60
        notes.append("DIV is neutral (60) for a single fund; overlap needs 2+ funds.")
    else:
        penalty = 0.5 * overlap.mean_pairwise + 0.5 * overlap.duplicated_share
        div = _score(99.0 * (1.0 - penalty))

    # RET -- +/- 1 percentage point of annual excess vs benchmark = +/- ~5 pts.
    if excess_return is None:
        ret = None
        needs.append(
            "RET unavailable: need dated purchase/redemption amounts and a terminal "
            "NAV to compute XIRR (manual entry with no purchases hits this)."
        )
    else:
        ret = _score(50.0 + 490.0 * excess_return)

    # FEE -- scored from absolute value-weighted Total TER by product decision
    # for v1, not because the benchmark fee is unavailable. Steeper than RET:
    # fees are certain and compound, returns are noisy.
    if fees.weighted_ter is None:
        fee = None
        if fees.total_value <= 0:
            needs.append("FEE unavailable: current holding value is zero, so there is no base to weight fees by.")
        else:
            needs.append("FEE unavailable: need Total TER for the held plan.")
    else:
        fee = _score(99.0 - FEE_SLOPE * max(0.0, fees.weighted_ter - FEE_FLOOR_TER))
        if fees.weighted_ter <= FEE_FLOOR_TER:
            notes.append("Portfolio TER is at or below the 0.5% anchor; FEE is capped at 99.")
        if fees.excess_ter is None:
            notes.append(
                "FEE scored on absolute TER by product decision; this provider has "
                "no benchmark TER, so excess cost vs benchmark is not reported."
            )

    # CON -- top-10 stock share and largest sector share, weighted 60/40.
    if concentration.total_exposure <= 0:
        con = None
        needs.append("CON unavailable: need per-fund equity holdings with industry labels.")
    else:
        top_sector = concentration.sectors[0].exposure if concentration.sectors else 0.0
        con_penalty = 0.6 * concentration.top10_share + 0.4 * top_sector
        con = _score(99.0 * (1.0 - con_penalty))

    # DSC -- continuity and regularity of recurring purchases, weighted 60/40.
    if discipline.sip_count == 0:
        dsc = 0
    else:
        dsc = _score(99.0 * (0.6 * discipline.continuity + 0.4 * discipline.regularity))

    # RSK -- 10% annualised vol is 'calm' (99), 30% is 'wild' (1), linear between.
    if volatility.annualized_vol is None:
        rsk = None
        needs.append(
            "RSK unavailable: need trailing-365-day daily NAV per scheme from the "
            "contract access layer."
        )
    else:
        vol = volatility.annualized_vol
        rsk = _score(99.0 - 490.0 * max(0.0, vol - 0.10))

    stats = Stats(DIV=div, RET=ret, FEE=fee, CON=con, DSC=dsc, RSK=rsk)

    available = {k: v for k, v in stats.model_dump().items() if v is not None}
    if not available:
        overall, tier = 0, "bronze"
        notes.append("No stat could be computed; rating is provisional.")
    else:
        weight_sum = sum(WEIGHTS[k] for k in available)
        overall = round(sum(WEIGHTS[k] * v for k, v in available.items()) / weight_sum)
        if len(available) < 6:
            notes.append(
                f"Overall uses {len(available)}/6 stats (weights renormalised over available stats)."
            )
        tier = (
            "icon" if overall >= 80
            else "gold" if overall >= 60
            else "silver" if overall >= 40
            else "bronze"
        )

    archetype = _archetype(stats, portfolio, overall)
    return stats, Rating(overall=overall, tier=tier, archetype=archetype, notes=notes), needs


def _archetype(stats: Stats, portfolio: Portfolio, overall: int) -> str:
    mapped = portfolio.mapped_schemes
    index_share = (
        sum(1 for s in mapped if s.is_index) / len(mapped) if mapped else 0.0
    )
    values = stats.model_dump()
    if all(v is not None for v in values.values()) and min(values.values()) >= 60 and overall >= 75:
        return "The All-Rounder"
    if stats.DIV is not None and stats.DIV < 40 and len(mapped) >= 3:
        return "The Overlapper"
    if index_share >= 0.5:
        return "Index Hugger"
    if stats.RSK is not None and stats.RSK < 40:
        return "The Rollercoaster"
    if stats.CON is not None and stats.CON < 40:
        return "The Concentrator"
    if stats.FEE is not None and stats.FEE < 60:
        return "The Fee Payer"
    if stats.RET is not None and stats.RET < 40:
        return "The Underperformer"
    if stats.DSC is not None and stats.DSC >= 85:
        return "SIP Machine"
    return "The Mixed Bag"


def benchmark_excess(
    portfolio_xirr: "object | None", benchmark: BenchmarkResult
) -> float | None:
    """Annualised portfolio XIRR minus benchmark XIRR, or None if either is missing."""
    rate = getattr(portfolio_xirr, "rate", None)
    bench_rate = benchmark.rate
    if rate is None or bench_rate is None:
        return None
    return float(rate) - float(bench_rate)
