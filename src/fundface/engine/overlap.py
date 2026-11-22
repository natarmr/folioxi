"""Holdings overlap (the DIV input).

Definitions (also documented in docs/SCORING.md):

* Pairwise overlap of funds A and B = sum over shared stock ISINs of
  ``min(weight_A, weight_B)``. Weights are fractions of each fund's NAV.
* Portfolio aggregate exposure for stock s = sum over funds f of
  ``value_share_f * weight_{f,s}``, where ``value_share_f`` is the fund's share of
  the invested value. It is the fraction of the investor's total money that
  ultimately sits in that stock (before rounding of equity weight sums).
* A stock is *duplicated* when 2+ of the investor's funds hold it.
* ``duplicated_share`` = sum of aggregate exposure over duplicated stocks /
  sum of aggregate exposure over all stocks. It answers: "of the money that is
  in stocks, what fraction sits in companies I own through more than one fund?"

Foreign holdings are included, per the project decision. No loader is used here:
holdings arrive through the ReferenceData access layer.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from .models import Holding, Portfolio
from .reference import ReferenceData


def pairwise_overlap(weights_a: Mapping[str, float], weights_b: Mapping[str, float]) -> float:
    """Sum of min(weight) over shared ISINs -- the project's overlap definition."""
    return sum(
        min(weights_a[isin], weights_b[isin])
        for isin in weights_a.keys() & weights_b.keys()
    )


class AggregateStock(BaseModel):
    isin: str
    name: str | None = None
    industry: str | None = None
    exposure: float
    fund_count: int
    is_foreign: bool = False


class PairOverlap(BaseModel):
    scheme_a: str
    scheme_b: str
    overlap: float


class OverlapResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    pairs: list[PairOverlap] = Field(default_factory=list)
    n_funds: int = 0
    mean_pairwise: float = 0.0
    max_pairwise: float = 0.0
    duplicated_share: float = 0.0
    top_duplicated: list[AggregateStock] = Field(default_factory=list)
    total_exposure: float = 0.0
    equity_coverage: float = 0.0
    notes: list[str] = Field(default_factory=list)


def aggregate_exposure(portfolio: Portfolio, reference: ReferenceData) -> dict[str, AggregateStock]:
    """Value-weighted stock exposure across all mapped schemes."""
    total = portfolio.total_value
    if total <= 0:
        return {}
    out: dict[str, AggregateStock] = {}
    for scheme in portfolio.mapped_schemes:
        if scheme.value <= 0:
            continue
        value_share = scheme.value / total
        holdings: Sequence[Holding] = reference.holdings(scheme.scheme_id)  # type: ignore[arg-type]
        for h in holdings:
            if h.weight <= 0:
                continue
            if h.isin in out:
                cur = out[h.isin]
                out[h.isin] = cur.model_copy(
                    update={
                        "exposure": cur.exposure + value_share * h.weight,
                        "fund_count": cur.fund_count + 1,
                    }
                )
            else:
                out[h.isin] = AggregateStock(
                    isin=h.isin,
                    name=h.name,
                    industry=h.industry,
                    exposure=value_share * h.weight,
                    fund_count=1,
                    is_foreign=h.is_foreign,
                )
    return out


def overlap_analytics(portfolio: Portfolio, reference: ReferenceData) -> OverlapResult:
    """Compute pairwise and portfolio-level overlap."""
    schemes = [s for s in portfolio.mapped_schemes if s.value > 0]
    notes: list[str] = []
    if portfolio.unmapped_schemes:
        notes.append(
            f"{len(portfolio.unmapped_schemes)} scheme(s) unmapped and excluded from overlap."
        )

    weights: dict[str, dict[str, float]] = {}
    for scheme in schemes:
        weights[scheme.scheme_id] = {  # type: ignore[index]
            h.isin: h.weight
            for h in reference.holdings(scheme.scheme_id)  # type: ignore[arg-type]
            if h.weight > 0
        }

    pairs: list[PairOverlap] = []
    ids = list(weights)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            pairs.append(
                PairOverlap(
                    scheme_a=ids[i],  # type: ignore[arg-type]
                    scheme_b=ids[j],  # type: ignore[arg-type]
                    overlap=pairwise_overlap(weights[ids[i]], weights[ids[j]]),
                )
            )
    mean_pair = sum(p.overlap for p in pairs) / len(pairs) if pairs else 0.0
    max_pair = max((p.overlap for p in pairs), default=0.0)

    exposure = aggregate_exposure(portfolio, reference)
    total_exposure = sum(s.exposure for s in exposure.values())
    duplicated = [s for s in exposure.values() if s.fund_count >= 2]
    dup_share = (
        sum(s.exposure for s in duplicated) / total_exposure if total_exposure > 0 else 0.0
    )
    top_dup = sorted(duplicated, key=lambda s: s.exposure, reverse=True)[:10]

    equity_cov = 0.0
    if portfolio.total_value > 0:
        equity_cov = sum(
            h.weight
            for s in schemes
            for h in reference.holdings(s.scheme_id)  # type: ignore[arg-type]
        ) / len(schemes) if schemes else 0.0

    if len(schemes) < 2:
        notes.append(
            "Fewer than two mapped funds: pairwise overlap is not meaningful "
            "(DIV is reported as neutral)."
        )
    return OverlapResult(
        pairs=pairs,
        n_funds=len(schemes),
        mean_pairwise=mean_pair,
        max_pairwise=max_pair,
        duplicated_share=dup_share,
        top_duplicated=top_dup,
        total_exposure=total_exposure,
        equity_coverage=equity_cov,
        notes=notes,
    )
