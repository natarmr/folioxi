from fundface.eda.overlap import pairwise_overlap


def test_no_shared_holdings():
    assert pairwise_overlap({"INE1": 0.5}, {"INE2": 0.5}) == 0.0


def test_full_containment():
    a = {"INE1": 0.4, "INE2": 0.3}
    b = {"INE1": 0.4, "INE2": 0.3, "INE3": 0.3}
    assert pairwise_overlap(a, b) == 0.7


def test_partial_overlap_uses_smaller_weight():
    a = {"INE1": 0.8, "INE2": 0.2}
    b = {"INE1": 0.3, "INE3": 0.7}
    assert abs(pairwise_overlap(a, b) - 0.3) < 1e-12
