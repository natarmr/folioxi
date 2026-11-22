"""Portfolio volatility (the RSK input), from NAV history only.

Definition: hold *today's* units constant and value them every day using each
scheme's daily NAV over the trailing window (default 365 days). Take daily
portfolio returns and annualise their standard deviation by sqrt(252).

This is explicitly a "current basket at constant weights" volatility, not the
volatility of the investor's actual historical account: past switches, SIPs and
redemptions changed units over time, and that account-level unit history is not
in the reference bundle. We do not invent one. If NAV history is missing, RSK is
reported as unavailable with the smallest data addition named.
"""

from __future__ import annotations

import math
import statistics
from datetime import timedelta

from pydantic import BaseModel, ConfigDict, Field

from .models import Portfolio
from .reference import ReferenceData


class VolatilityResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    annualized_vol: float | None = None
    daily_obs: int = 0
    coverage: float = 0.0
    window_days: int = 365
    notes: list[str] = Field(default_factory=list)


def portfolio_volatility(
    portfolio: Portfolio,
    reference: ReferenceData,
    lookback_days: int = 365,
) -> VolatilityResult:
    end = portfolio.valuation_date
    start = end - timedelta(days=lookback_days)
    notes: list[str] = []
    series: dict[str, dict] = {}
    covered_value = 0.0
    total_value = portfolio.total_value

    for scheme in portfolio.mapped_schemes:
        if scheme.value <= 0:
            continue
        hist = reference.nav_history(scheme.scheme_id, start, end)  # type: ignore[arg-type]
        usable = {p.date: p.nav for p in hist if p.nav > 0}
        if len(usable) < 2:
            notes.append(
                f"Insufficient NAV history for {scheme.scheme_id}; excluded from RSK."
            )
            continue
        series[scheme.scheme_id] = usable  # type: ignore[index]
        covered_value += scheme.value

    if not series:
        return VolatilityResult(
            notes=notes
            + [
                "RSK not computable: no scheme has NAV history. Smallest data "
                "addition: daily NAV series per scheme for the trailing 365 days."
            ],
            window_days=lookback_days,
        )

    common = set(next(iter(series.values())))
    for points in series.values():
        common &= set(points)
    dates = sorted(common)
    if len(dates) < 3:
        return VolatilityResult(
            coverage=covered_value / total_value if total_value > 0 else 0.0,
            notes=notes
            + ["Fewer than three common NAV dates; RSK not computable."],
            window_days=lookback_days,
        )

    values = [
        sum(
            scheme.closing_units * series[scheme.scheme_id][d]  # type: ignore[index]
            for scheme in portfolio.mapped_schemes
            if scheme.value > 0 and scheme.scheme_id in series
        )
        for d in dates
    ]
    if any(v <= 0 for v in values):
        return VolatilityResult(
            coverage=covered_value / total_value if total_value > 0 else 0.0,
            notes=notes + ["Non-positive portfolio value in NAV series; RSK skipped."],
            window_days=lookback_days,
        )
    returns = [values[i] / values[i - 1] - 1.0 for i in range(1, len(values))]
    vol = statistics.pstdev(returns) * math.sqrt(252)
    if total_value > 0 and covered_value < total_value * 0.999:
        notes.append(
            f"RSK covers {covered_value / total_value:.0%} of invested value; "
            "schemes without NAV history are excluded."
        )
    return VolatilityResult(
        annualized_vol=vol,
        daily_obs=len(returns),
        coverage=covered_value / total_value if total_value > 0 else 0.0,
        window_days=lookback_days,
        notes=notes,
    )
