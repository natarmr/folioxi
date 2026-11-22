"""SIP discipline (the DSC input).

Definitions:

* A *recurring purchase* is any transaction tagged ``sip`` in the CAS tape.
* ``continuity`` = distinct calendar months with >=1 SIP / calendar months from
  the first SIP to the valuation date, inclusive. Missing months break discipline.
* Intervals are gaps in days between consecutive SIPs of the same scheme.
  ``regularity`` = clamp(1 - (stddev / mean) / 0.5, 0, 1). A perfectly monthly
  SIP has a tiny coefficient of variation and scores near 1; erratic gaps score 0.
* Both components are 0..1; DSC combines them in scoring.py.

If no SIPs are present the stat is still reported as 0, but the Result says the
data addition needed for a fair reading: an explicit SIP flag on every parsed
transaction (CAS descriptions do not always say "SIP").
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from .models import Portfolio, TxnKind


class DisciplineResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    sip_count: int = 0
    active_months: int = 0
    span_months: int = 0
    continuity: float = 0.0
    regularity: float = 0.0
    notes: list[str] = Field(default_factory=list)


def _month_index(d: date) -> int:
    return d.year * 12 + d.month


def sip_discipline(portfolio: Portfolio) -> DisciplineResult:
    notes: list[str] = []
    by_scheme: dict[str, list[date]] = defaultdict(list)
    all_dates: list[date] = []
    for scheme in portfolio.schemes:
        for txn in scheme.transactions:
            if txn.kind is TxnKind.SIP:
                key = scheme.scheme_id or scheme.scheme_name
                by_scheme[key].append(txn.date)
                all_dates.append(txn.date)

    if not all_dates:
        return DisciplineResult(
            notes=[
                "No recurring (SIP) purchases in the parsed tape. DSC is 0, not an "
                "estimate. Smallest data addition: an explicit is_sip flag on each "
                "parsed transaction so auto-debits described differently are counted."
            ]
        )

    active = {_month_index(d) for d in all_dates}
    first, end = min(all_dates), max(portfolio.valuation_date, max(all_dates))
    span = _month_index(end) - _month_index(first) + 1
    continuity = len(active) / span if span > 0 else 0.0

    intervals: list[float] = []
    for dates in by_scheme.values():
        ordered = sorted(dates)
        intervals.extend(
            (b - a).days for a, b in zip(ordered, ordered[1:])
        )
    if len(intervals) >= 2:
        mean = statistics.fmean(intervals)
        if mean > 0:
            cv = statistics.pstdev(intervals) / mean
            regularity = max(0.0, min(1.0, 1.0 - cv / 0.5))
        else:
            regularity = 0.0
    else:
        regularity = 0.0
        notes.append(
            "Fewer than two SIP gaps: regularity cannot be assessed and is set to 0; "
            "smallest data addition is the full dated transaction tape."
        )

    if continuity < 1.0:
        notes.append("Some calendar months in the SIP window had no purchase.")
    return DisciplineResult(
        sip_count=len(all_dates),
        active_months=len(active),
        span_months=span,
        continuity=continuity,
        regularity=regularity,
        notes=notes,
    )
