"""Fee drag (the FEE input).

Total TER, not base TER: since the 2026 AMFI restructure the investor pays four
components (base + brokerage + transaction + statutory) and the disclosed Total
TER is their exact sum. The plan in the CAS decides which column to use; a
regular plan typically costs about 1 pp/yr more than the same direct plan.

Projection rule (no return guessing): we show the cumulative rupees paid if the
portfolio value stayed flat and gross return were 0%. That isolates cost. It is
an illustration, not a forecast -- no return assumption is smuggled in.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .models import Portfolio
from .reference import ReferenceData


class FeeRow(BaseModel):
    scheme_id: str
    plan: str | None
    value: float
    ter: float | None
    annual_cost_inr: float


class FeeResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    rows: list[FeeRow] = Field(default_factory=list)
    total_value: float = 0.0
    weighted_ter: float | None = None
    annual_cost_inr: float = 0.0
    benchmark_ter: float | None = None
    excess_ter: float | None = None
    excess_cost_inr: float | None = None
    projection: dict[str, float] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


def fee_drag(portfolio: Portfolio, reference: ReferenceData, horizons: tuple[int, ...] = (10, 20)) -> FeeResult:
    notes: list[str] = []
    rows: list[FeeRow] = []
    total_value = portfolio.total_value
    cost_total = 0.0
    priced_value = 0.0

    for scheme in portfolio.mapped_schemes:
        ter = reference.total_ter(scheme.scheme_id, scheme.plan or "")
        if ter is None:
            notes.append(f"No Total TER for {scheme.scheme_id} / {scheme.plan}; row excluded from averages.")
        value = scheme.value
        annual = value * (ter or 0.0)
        cost_total += annual
        if ter is not None:
            priced_value += value
        rows.append(
            FeeRow(
                scheme_id=scheme.scheme_id,  # type: ignore[arg-type]
                plan=scheme.plan,
                value=value,
                ter=ter,
                annual_cost_inr=annual,
            )
        )

    weighted_ter = cost_total / priced_value if priced_value > 0 else None
    benchmark_ter = reference.benchmark_ter()
    excess_ter = (
        weighted_ter - benchmark_ter
        if weighted_ter is not None and benchmark_ter is not None
        else None
    )
    excess_cost = (
        excess_ter * total_value if excess_ter is not None else None
    )
    if benchmark_ter is None:
        notes.append(
            "Benchmark Total TER is not in the curated contract; the rupee "
            "difference vs benchmark is not reported. The FEE stat is scored "
            "from the absolute value-weighted TER instead."
        )

    projection: dict[str, float] = {}
    if weighted_ter is not None:
        for years in horizons:
            # 0% gross return, no further flows: AUM decays by TER each year.
            projection[f"{years}y_cost_no_return"] = total_value * (
                1.0 - (1.0 - weighted_ter) ** years
            )
    if benchmark_ter is not None:
        for years in horizons:
            projection[f"{years}y_benchmark_cost_no_return"] = total_value * (
                1.0 - (1.0 - benchmark_ter) ** years
            )

    if total_value <= 0:
        notes.append("Zero portfolio value: fee drag is reported as zero.")
    return FeeResult(
        rows=rows,
        total_value=total_value,
        weighted_ter=weighted_ter,
        annual_cost_inr=cost_total,
        benchmark_ter=benchmark_ter,
        excess_ter=excess_ter,
        excess_cost_inr=excess_cost,
        projection=projection,
        notes=notes,
    )
