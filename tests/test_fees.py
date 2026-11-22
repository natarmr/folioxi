"""Golden-value tests for fee drag projections."""

from __future__ import annotations

import pytest

from fundface.engine import analyze, fee_drag
from fundface.engine.models import ManualEntry
from fundface.engine.ingest import portfolio_from_manual

from synthetic import AS_OF, FakeReference, BENCH_TER


def _portfolio():
    a = ManualEntry(scheme_name="A", isin="INF001A01", plan="Direct", units=1000.0, nav=100.0)
    b = ManualEntry(scheme_name="B", isin="INF001B02", plan="Regular",
                    units=100000.0 / 101.0, nav=101.0)
    return portfolio_from_manual([a, b], FakeReference(), valuation_date=AS_OF)


def test_golden_weighted_ter_and_annual_cost():
    r = fee_drag(_portfolio(), FakeReference())
    assert r.total_value == pytest.approx(200000.0)
    assert r.weighted_ter == pytest.approx(0.016, abs=1e-9)
    assert r.annual_cost_inr == pytest.approx(3200.0, abs=1e-6)
    assert r.benchmark_ter == BENCH_TER
    assert r.excess_ter == pytest.approx(0.010, abs=1e-9)
    assert r.excess_cost_inr == pytest.approx(2000.0, abs=1e-6)


def test_golden_projection_uses_zero_return_assumption():
    r = fee_drag(_portfolio(), FakeReference(), horizons=(10,))
    expected = 200000.0 * (1.0 - (1.0 - 0.016) ** 10)
    assert r.projection["10y_cost_no_return"] == pytest.approx(expected, abs=1e-6)


def test_fee_stat_uses_absolute_ter():
    a = ManualEntry(scheme_name="A", isin="INF001A01", plan="Direct", units=1000.0, nav=100.0)
    p = portfolio_from_manual([a], FakeReference(), valuation_date=AS_OF)
    r = analyze(p, FakeReference())
    assert r.stats.FEE == round(99.0 - 4000.0 * (0.010 - 0.005))


def test_direct_plan_cheaper_than_regular():
    direct = ManualEntry(scheme_name="A", isin="INF001A01", plan="Direct", units=1000.0, nav=100.0)
    regular = direct.model_copy(update={"plan": "Regular"})
    pd = portfolio_from_manual([direct], FakeReference(), valuation_date=AS_OF)
    pr = portfolio_from_manual([regular], FakeReference(), valuation_date=AS_OF)
    assert fee_drag(pd, FakeReference()).weighted_ter < fee_drag(pr, FakeReference()).weighted_ter
