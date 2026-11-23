"""Public entry point: ``analyze(portfolio) -> Result``.

Stateless by construction: every input arrives as an argument, everything is
returned, and nothing is cached or written to disk. The only data source is the
shared contract access layer via ``ReferenceData``.
"""

from __future__ import annotations

from datetime import timedelta

from pydantic import BaseModel, ConfigDict, Field

from .benchmark import BenchmarkResult, replay_benchmark
from .concentration import ConcentrationResult, concentration
from .discipline import DisciplineResult, sip_discipline
from .fees import FeeResult, fee_drag
from .models import Portfolio, UnmappedScheme
from .overlap import OverlapResult, overlap_analytics
from .reference import ReferenceData, get_reference
from .scoring import Rating, Stats, benchmark_excess, score_stats
from .volatility import VolatilityResult, portfolio_volatility
from .xirr import XirrResult, with_terminal_value, xirr

SCHEMA_VERSION = "1.1"

STAT_LABELS: dict[str, str] = {
    "DIV": "Diversification (overlap)",
    "RET": "Return vs benchmark",
    "FEE": "Annual fee drag",
    "CON": "Concentration",
    "DSC": "SIP discipline",
    "RSK": "Current-basket volatility (constant weights, not your historical risk)",
}


class Analytics(BaseModel):
    xirr: XirrResult
    benchmark: BenchmarkResult
    excess_return: float | None = None
    overlap: OverlapResult
    fees: FeeResult
    concentration: ConcentrationResult
    discipline: DisciplineResult
    volatility: VolatilityResult


class Result(BaseModel):
    """Everything on the card, plus the numbers needed to reproduce it.

    Deliberately free of PAN / name / email / phone / address / folio. Only public
    fund identifiers and derived numbers appear.
    """

    model_config = ConfigDict(frozen=True)

    schema_version: str = SCHEMA_VERSION
    as_of: str
    source: str
    n_schemes: int
    unmapped_schemes: list[UnmappedScheme] = Field(default_factory=list)
    stats: Stats
    overall: int
    tier: str
    archetype: str
    composition: str = "mixed"
    stat_labels: dict[str, str] = Field(default_factory=lambda: dict(STAT_LABELS))
    analytics: Analytics
    warnings: list[str] = Field(default_factory=list)
    data_needs: list[str] = Field(default_factory=list)


def analyze(portfolio: Portfolio, reference: ReferenceData | None = None) -> Result:
    """Compute all six stats, the overall rating, tier and archetype."""
    ref = reference if reference is not None else get_reference()

    flows = [
        (txn.date, txn.cashflow)
        for scheme in portfolio.schemes
        for txn in scheme.transactions
    ]
    portfolio_xirr = xirr(
        with_terminal_value(flows, portfolio.valuation_date, portfolio.total_value)
    )

    earliest = min((d for d, _ in flows), default=portfolio.valuation_date - timedelta(days=365))
    bench_history = ref.benchmark_nav_history(earliest, portfolio.valuation_date)
    benchmark = replay_benchmark(flows, bench_history, portfolio.valuation_date)
    excess = benchmark_excess(portfolio_xirr, benchmark)

    overlap = overlap_analytics(portfolio, ref)
    fees = fee_drag(portfolio, ref)
    conc = concentration(portfolio, ref)
    disc = sip_discipline(portfolio)
    vol = portfolio_volatility(portfolio, ref)

    stats, rating, needs = score_stats(
        portfolio=portfolio,
        overlap=overlap,
        excess_return=excess,
        fees=fees,
        concentration=conc,
        discipline=disc,
        volatility=vol,
    )

    if portfolio.total_value <= 0:
        # A fully redeemed portfolio has no current holdings to describe. The
        # realised XIRR remains in analytics, but the six card stats are blank.
        stats = Stats()
        rating = Rating(
            overall=0,
            tier="bronze",
            archetype="No Open Holdings",
            notes=["Portfolio value is zero: card stats are not meaningful."],
        )
        needs.append("No current holdings: add an open position to compute card stats.")

    mapped = portfolio.mapped_schemes
    if mapped:
        index_share = sum(1 for s in mapped if s.is_index) / len(mapped)
        composition = (
            "index_only" if index_share >= 0.999
            else "index_majority" if index_share >= 0.5
            else "mixed"
        )
    else:
        composition = "none"

    warnings: list[str] = list(portfolio.warnings)
    for block in (portfolio_xirr.notes, benchmark.notes, overlap.notes, fees.notes, conc.notes, disc.notes, vol.notes, rating.notes):
        warnings.extend(block)
    if not portfolio_xirr.ok and portfolio_xirr.reason:
        warnings.append(f"Portfolio XIRR: {portfolio_xirr.reason}")

    return Result(
        as_of=portfolio.valuation_date.isoformat(),
        source=portfolio.source,
        n_schemes=len(portfolio.mapped_schemes),
        unmapped_schemes=portfolio.unmapped_schemes,
        stats=stats,
        overall=rating.overall,
        tier=rating.tier,
        archetype=rating.archetype,
        composition=composition,
        analytics=Analytics(
            xirr=portfolio_xirr,
            benchmark=benchmark,
            excess_return=excess,
            overlap=overlap,
            fees=fees,
            concentration=conc,
            discipline=disc,
            volatility=vol,
        ),
        warnings=warnings,
        data_needs=needs,
    )
