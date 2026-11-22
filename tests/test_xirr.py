"""Golden values, edge cases and an independent solver for XIRR."""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from fundface.engine import npv, with_terminal_value, xirr, xirr_newton

D = date


def test_golden_one_year_ten_percent():
    r = xirr([(D(2025, 1, 1), -1000.0), (D(2026, 1, 1), 1100.0)])
    assert r.ok and r.rate == pytest.approx(0.10, abs=1e-9)
    assert r.npv_at_rate == pytest.approx(0.0, abs=1e-8)


def test_golden_two_years_zero_return():
    r = xirr([(D(2024, 1, 1), -1000.0), (D(2026, 1, 1), 1000.0)])
    assert r.ok and r.rate == pytest.approx(0.0, abs=1e-9)


def test_golden_monthly_sip_matches_newton():
    flows = [(D(2025, m, 1), -1000.0) for m in range(1, 13)]
    flows.append((D(2026, 1, 1), 13500.0))
    bisect = xirr(flows)
    newton = xirr_newton(flows)
    assert bisect.ok and newton.ok
    assert bisect.rate == pytest.approx(newton.rate, abs=1e-7)


def test_all_negative_has_no_solution():
    r = xirr([(D(2025, 1, 1), -1000.0), (D(2026, 1, 1), -500.0)])
    assert not r.ok and "sign" in r.reason


def test_all_positive_has_no_solution():
    r = xirr([(D(2025, 1, 1), 1000.0), (D(2026, 1, 1), 500.0)])
    assert not r.ok and r.rate is None


def test_single_flow_and_empty_flows():
    assert not xirr([(D(2025, 1, 1), -1000.0)]).ok
    assert not xirr([]).ok


def test_same_day_zero_net_is_zero_rate():
    r = xirr([(D(2025, 1, 1), -1000.0), (D(2025, 1, 1), 1000.0)])
    assert r.ok and r.rate == 0.0


def test_very_short_period_is_flagged():
    r = xirr([(D(2025, 1, 1), -1000.0), (D(2025, 1, 10), 1010.0)])
    assert r.ok and any("short" in n.lower() for n in r.notes)


def test_npv_zero_at_solved_rate():
    flows = [(D(2024, 3, 1), -500.0), (D(2025, 3, 1), -300.0), (D(2026, 3, 1), 950.0)]
    r = xirr(flows)
    assert r.ok and npv(r.rate, flows) == pytest.approx(0.0, abs=1e-4)


def test_with_terminal_value_appends_flow():
    flows = [(D(2025, 1, 1), -100.0)]
    out = with_terminal_value(flows, D(2026, 1, 1), 110.0)
    assert out[-1] == (D(2026, 1, 1), 110.0)


def test_property_bisection_matches_newton_on_random_flows():
    rng = random.Random(20261122)
    start = D(2020, 1, 1)
    compared = 0
    for _ in range(100):
        flows = []
        for _ in range(rng.randint(2, 8)):
            day = start + timedelta(days=rng.randint(0, 1800))
            flows.append((day, -float(rng.randint(100, 1000))))
        # one terminal inflow large enough to guarantee a positive root
        flows.append((start + timedelta(days=2000), float(rng.randint(2000, 6000))))
        a, b = xirr(flows), xirr_newton(flows)
        if a.ok and b.ok:
            assert a.rate == pytest.approx(b.rate, abs=1e-6)
            compared += 1
    assert compared >= 80


def test_property_rate_in_valid_range():
    rng = random.Random(7)
    for _ in range(50):
        flows = [
            (D(2020, 1, 1) + timedelta(days=rng.randint(0, 1000)), -1000.0),
            (D(2024, 1, 1), float(rng.randint(1000, 5000))),
        ]
        r = xirr(flows)
        assert r.rate is None or -0.9999 <= r.rate <= 1e6
