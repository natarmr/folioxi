"""XIRR: money-weighted annualised return from dated cash flows.

Plain language
--------------
If you put money in and take money out on different dates, a simple "return =
profit / money in" is misleading, because a rupee invested three years ago had
three years to work while a rupee invested last month had one. XIRR finds the
single annual rate ``r`` that makes the present value of all your dated flows
add up to zero:

    sum( cf_i / (1 + r) ** ((day_i - day_0) / 365) ) = 0

Here ``cf_i`` is negative when you paid money into the fund and positive when
you took money out, plus a final positive flow for the value of what you still
hold. A bigger ``r`` means your money worked harder. XIRR is a *descriptive*
number: it is the rate that fits your actual timing, not a forecast.

Numerical approach
------------------
The NPV function is monotonically decreasing in ``r`` whenever flows change
sign, so there is at most one root. We scan a fixed grid of rates to bracket the
root, then bisect. Grid + bisection avoids the divergence of Newton's method
near r = -1 and handles zero/negative flows without a guess. A second,
independent Newton solver (``xirr_newton``) exists for cross-validation in tests.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

CashFlow = tuple[date, float]

_DAYS_PER_YEAR = 365.0
_GRID = (
    -0.9999, -0.99, -0.9, -0.75, -0.5, -0.25, -0.1,
    0.0, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 50.0, 100.0, 1000.0, 1e6,
)


class XirrResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    rate: float | None = None
    npv_at_rate: float | None = None
    iterations: int = 0
    span_days: int = 0
    reason: str | None = None
    notes: list[str] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.rate is not None


def _day_offsets(flows: Sequence[CashFlow]) -> tuple[list[float], int]:
    day0 = min(d for d, _ in flows)
    times = [(d - day0).days / _DAYS_PER_YEAR for d, _ in flows]
    return times, (max(d for d, _ in flows) - day0).days


def npv(rate: float, flows: Sequence[CashFlow]) -> float:
    """Net present value of dated flows at annual rate ``rate``."""
    if not flows:
        return 0.0
    times, _ = _day_offsets(flows)
    if rate <= -1.0:
        return math.nan
    log1p = math.log1p(rate)
    total = 0.0
    for (_, cf), t in zip(flows, times):
        exponent = -t * log1p
        if exponent > 700:  # avoid OverflowError; the term is enormous anyway
            factor = math.inf
        else:
            factor = math.exp(exponent)
        total += cf * factor
    return total


def xirr(
    flows: Sequence[CashFlow],
    *,
    tol: float = 1e-8,
    max_iter: int = 200,
) -> XirrResult:
    """Solve for the annualised money-weighted return.

    Returns ``XirrResult``; ``rate is None`` means "no meaningful rate exists",
    with ``reason`` saying why. We never raise on bad data -- the caller decides
    how to surface it.
    """
    flows = sorted(flows, key=lambda p: p[0])
    if not flows:
        return XirrResult(reason="No cash flows supplied.")
    times, span = _day_offsets(flows)
    notes: list[str] = []
    if 0 < span < 30:
        notes.append(
            "Very short investment period; XIRR is arithmetically valid but "
            "sensitive to a few days of timing."
        )

    if len(flows) < 2:
        return XirrResult(reason="Fewer than two cash flows.", span_days=span, notes=notes)
    if not any(cf > 0 for _, cf in flows) or not any(cf < 0 for _, cf in flows):
        return XirrResult(
            reason="Cash flows do not change sign (need money in and money out).",
            span_days=span,
            notes=notes,
        )
    if span == 0:
        # All flows on one day: only the trivial r that balances the sum exists.
        net = sum(cf for _, cf in flows)
        if abs(net) < 1e-12:
            return XirrResult(rate=0.0, npv_at_rate=0.0, span_days=0, notes=notes)
        return XirrResult(
            reason="All cash flows fall on the same day; no time value to solve.",
            span_days=0,
            notes=notes,
        )

    values = [npv(r, flows) for r in _GRID]
    bracket: tuple[float, float] | None = None
    for i in range(len(_GRID) - 1):
        a, b = values[i], values[i + 1]
        if not (math.isfinite(a) and math.isfinite(b)):
            continue
        if a == 0.0:
            return XirrResult(
                rate=_GRID[i], npv_at_rate=0.0, span_days=span, notes=notes
            )
        if (a > 0 > b) or (a < 0 < b):
            bracket = (_GRID[i], _GRID[i + 1])
            break
    if bracket is None:
        return XirrResult(
            reason="No rate between -99.99% and 1e8% zeroes the net present value.",
            span_days=span,
            notes=notes,
        )

    lo, hi = bracket
    f_lo = npv(lo, flows)
    for it in range(1, max_iter + 1):
        mid = 0.5 * (lo + hi)
        f_mid = npv(mid, flows)
        if abs(f_mid) < 1e-10 or (hi - lo) < tol:
            return XirrResult(
                rate=mid,
                npv_at_rate=f_mid,
                iterations=it,
                span_days=span,
                notes=notes,
            )
        if (f_mid > 0) == (f_lo > 0):
            lo, f_lo = mid, f_mid
        else:
            hi = mid
    mid = 0.5 * (lo + hi)
    return XirrResult(
        rate=mid,
        npv_at_rate=npv(mid, flows),
        iterations=max_iter,
        span_days=span,
        notes=notes + ["Bisection hit the iteration limit."],
    )


def xirr_newton(
    flows: Sequence[CashFlow], *, guess: float = 0.1, max_iter: int = 100
) -> XirrResult:
    """Independent Newton-Raphson solver used only to cross-check :func:`xirr`.

    Deliberately a different algorithm: analytic derivative, no bracketing grid.
    It can fail where bisection succeeds; that is the point of the comparison.
    """
    flows = sorted(flows, key=lambda p: p[0])
    times, span = _day_offsets(flows)
    if len(flows) < 2 or not any(cf > 0 for _, cf in flows) or not any(cf < 0 for _, cf in flows):
        return XirrResult(reason="Newton: flows are degenerate.", span_days=span)
    r = guess
    for it in range(1, max_iter + 1):
        f = npv(r, flows)
        # d/dr [cf * exp(-t*log1p(r))] = cf * exp(...) * (-t/(1+r))
        deriv = 0.0
        log1p = math.log1p(r)
        for (_, cf), t in zip(flows, times):
            exponent = -t * log1p
            factor = math.exp(exponent) if exponent < 700 else math.inf
            deriv += cf * factor * (-t / (1.0 + r))
        if abs(f) < 1e-10:
            return XirrResult(rate=r, npv_at_rate=f, iterations=it, span_days=span)
        if deriv == 0 or not math.isfinite(deriv):
            return XirrResult(reason="Newton: zero/non-finite derivative.", span_days=span)
        nxt = r - f / deriv
        if nxt <= -1 or not math.isfinite(nxt):
            return XirrResult(reason="Newton: stepped outside r > -1.", span_days=span)
        if abs(nxt - r) < 1e-10:
            return XirrResult(rate=nxt, npv_at_rate=npv(nxt, flows), iterations=it, span_days=span)
        r = nxt
    return XirrResult(reason="Newton: no convergence.", span_days=span)


def with_terminal_value(
    flows: Sequence[CashFlow], valuation_date: date, terminal_value: float
) -> list[CashFlow]:
    """Append the 'what you still hold today' positive cash flow."""
    out = list(flows)
    if terminal_value != 0.0:
        out.append((valuation_date, terminal_value))
    return out
