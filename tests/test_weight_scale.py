"""Weight-unit inference: the equal-weight bug must not come back."""

from __future__ import annotations

import pytest

from fundface.parsers.base import infer_weight_scale


def test_percent_style_broad_equal_weight():
    # 100 stocks at ~0.8-1.2 percent: the old max()>1.5 rule said "fraction".
    weights = [0.8 + (0.395 / 99) * i for i in range(100)]
    assert sum(weights) == pytest.approx(99.75)
    assert infer_weight_scale(weights) == 100.0


def test_percent_style_concentrated_fund():
    assert infer_weight_scale([5.0, 4.5, 3.0]) == 100.0


def test_fraction_style_fund():
    assert infer_weight_scale([0.05, 0.04, 0.03, 0.88]) == 1.0
    assert infer_weight_scale([0.05] * 20) == 1.0


def test_sbi_single_value_probe():
    # SBI passes its GRAND TOTAL row as a one-element list.
    assert infer_weight_scale([100.0]) == 100.0
    assert infer_weight_scale([1.0]) == 1.0
    assert infer_weight_scale([0.7]) == 1.0


def test_empty_input_is_neutral():
    assert infer_weight_scale([]) == 1.0
