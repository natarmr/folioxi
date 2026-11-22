"""Concentration (the CON input): top stocks, sectors, and foreign exposure."""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, ConfigDict, Field

from .models import Portfolio
from .overlap import AggregateStock, aggregate_exposure
from .reference import ReferenceData


class SectorExposure(BaseModel):
    sector: str
    exposure: float


class ConcentrationResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    top10_share: float = 0.0
    top10_stocks: list[AggregateStock] = Field(default_factory=list)
    sectors: list[SectorExposure] = Field(default_factory=list)
    foreign_share: float = 0.0
    hhi: float = 0.0
    total_exposure: float = 0.0
    notes: list[str] = Field(default_factory=list)


def concentration(portfolio: Portfolio, reference: ReferenceData) -> ConcentrationResult:
    """Concentration of the value-weighted stock basket.

    Sector buckets come from the disclosure's ``industry`` field; holdings
    flagged foreign are counted in their industry bucket AND separately reported
    in ``foreign_share`` so international exposure is never hidden.
    """
    exposure = aggregate_exposure(portfolio, reference)
    total = sum(s.exposure for s in exposure.values())
    notes: list[str] = []
    if total <= 0:
        notes.append("No holdings exposure available; concentration not computable.")
        return ConcentrationResult(notes=notes)

    ordered = sorted(exposure.values(), key=lambda s: s.exposure, reverse=True)
    top10 = ordered[:10]
    sector_sums: dict[str, float] = defaultdict(float)
    for stock in exposure.values():
        sector = (stock.industry or "Unclassified").strip() or "Unclassified"
        sector_sums[sector] += stock.exposure
    foreign = sum(s.exposure for s in exposure.values() if s.is_foreign)
    hhi = sum((s.exposure / total) ** 2 for s in exposure.values())

    if any(s.industry is None for s in exposure.values()):
        notes.append("Some holdings lack an industry label; bucketed as 'Unclassified'.")
    return ConcentrationResult(
        top10_share=sum(s.exposure for s in top10) / total,
        top10_stocks=top10,
        sectors=[
            SectorExposure(sector=k, exposure=v / total)
            for k, v in sorted(sector_sums.items(), key=lambda kv: kv[1], reverse=True)
        ],
        foreign_share=foreign / total,
        hhi=hhi,
        total_exposure=total,
        notes=notes,
    )
