"""Overlap golden values and properties, plus portfolio-level aggregation."""

from __future__ import annotations

import random

import pytest

from fundface.engine import pairwise_overlap
from fundface.engine.overlap import aggregate_exposure, overlap_analytics

from synthetic import FakeReference, manual_portfolio, monthly_sips
from datetime import date


def test_golden_partial_overlap_uses_smaller_weight():
    a = {"INE1": 0.8, "INE2": 0.2}
    b = {"INE1": 0.3, "INE3": 0.7}
    assert abs(pairwise_overlap(a, b) - 0.3) < 1e-12


def test_property_overlap_is_symmetric():
    rng = random.Random(1)
    for _ in range(100):
        isins = [f"INE{i}" for i in range(8)]
        a = {i: rng.random() for i in isins if rng.random() < 0.6}
        b = {i: rng.random() for i in isins if rng.random() < 0.6}
        assert pairwise_overlap(a, b) == pairwise_overlap(b, a)


def test_property_overlap_between_zero_and_one():
    rng = random.Random(2)
    for _ in range(100):
        isins = [f"INE{i}" for i in range(10)]
        ra, rb = [rng.random() for _ in isins], [rng.random() for _ in isins]
        a = {i: w / sum(ra) for i, w in zip(isins, ra)}
        b = {i: w / sum(rb) for i, w in zip(isins, rb)}
        value = pairwise_overlap(a, b)
        assert 0.0 <= value <= 1.0


def test_duplicate_scheme_does_not_change_exposure():
    """Holding the same fund twice (two folios) must not double its exposure."""
    purchases = monthly_sips("FUND_A", 12, 1000, date(2025, 11, 15), nav=96)
    once = manual_portfolio([("FUND_A", None, purchases, "Direct")])
    twice = manual_portfolio([
        ("FUND_A", None, purchases, "Direct"),
        ("FUND_A", None, purchases, "Direct"),
    ])
    ref = FakeReference()
    e1 = aggregate_exposure(once, ref)
    e2 = aggregate_exposure(twice, ref)
    assert set(e1) == set(e2)
    for isin in e1:
        assert e1[isin].exposure == e2[isin].exposure
    assert len(twice.schemes) == 1  # merged by scheme_id


def test_identical_funds_have_full_pairwise_overlap():
    p = manual_portfolio([
        ("FUND_A", None, monthly_sips("FUND_A", 6, 1000, date(2025, 11, 15), nav=96), "Direct"),
        ("FUND_B", None, monthly_sips("FUND_B", 6, 1000, date(2025, 11, 15), nav=96), "Direct"),
    ])
    r = overlap_analytics(p, FakeReference())
    assert len(r.pairs) == 1
    assert r.pairs[0].overlap == pytest.approx(0.95, abs=1e-9)
    assert r.duplicated_share > 0.9


def test_portfolio_exposure_weights_by_value():
    p = manual_portfolio([
        ("FUND_C", 1000.0, [], "Direct"),
        ("FUND_D", 3000.0, [], "Direct"),
    ])
    r = overlap_analytics(p, FakeReference())
    assert 0.0 < r.duplicated_share < 1.0
    assert r.total_exposure > 0
    assert r.top_duplicated[0].fund_count >= 2
