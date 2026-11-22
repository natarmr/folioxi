"""Benchmark return (RET): replay the investor's dated money into an index fund."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from .models import NavPoint
from .xirr import CashFlow, XirrResult, xirr


class BenchmarkResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    benchmark_xirr: XirrResult
    terminal_value: float = 0.0
    units_tracked: float = 0.0
    notes: list[str] = Field(default_factory=list)

    @property
    def rate(self) -> float | None:
        return self.benchmark_xirr.rate


def _nav_on_or_before(history: Sequence[NavPoint], day: date) -> float | None:
    """Use the most recent available NAV on or before ``day`` (lazy lookup)."""
    eligible = [p for p in history if p.date <= day]
    if eligible:
        return max(eligible, key=lambda p: p.date).nav
    if history:  # flow predates the history: use the earliest available NAV
        return min(history, key=lambda p: p.date).nav
    return None


def replay_benchmark(
    flows: Sequence[CashFlow],
    history: Sequence[NavPoint],
    terminal_date: date,
) -> BenchmarkResult:
    """Invest/sell the same cash flows in the benchmark fund and value the result.

    A negative investor flow buys benchmark units; a positive flow sells them.
    If a redemption exceeds units held we allow the unit balance to go negative
    (a documented simplification -- it means 'borrow the benchmark at that NAV').
    The terminal flow is the resulting unit balance valued at the last NAV.
    """
    history = sorted(history, key=lambda p: p.date)
    notes: list[str] = []
    if not history:
        return BenchmarkResult(
            benchmark_xirr=XirrResult(reason="No benchmark NAV history available."),
            notes=["RET not computable: benchmark NAV history is missing."],
        )
    if len(history) < 2:
        notes.append("Only one benchmark NAV point; terminal value uses that single price.")

    units = 0.0
    for day, cf in sorted(flows, key=lambda p: p[0]):
        nav = _nav_on_or_before(history, day)
        if nav is None or nav <= 0:
            notes.append(f"No usable benchmark NAV on {day.isoformat()}; flow skipped.")
            continue
        units += -cf / nav
    last_nav = history[-1].nav
    terminal = units * last_nav
    benchmark_flows = list(flows)
    if terminal != 0.0:
        benchmark_flows.append((terminal_date, terminal))
    return BenchmarkResult(
        benchmark_xirr=xirr(benchmark_flows),
        terminal_value=terminal,
        units_tracked=units,
        notes=notes,
    )
