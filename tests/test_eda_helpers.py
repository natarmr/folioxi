from fundface.eda.joins import name_similarity, normalize_name
from fundface.eda.parse_holdings import ISIN_RE, _weight_scale


def test_normalize_name_drops_plan_and_legal_noise():
    a = normalize_name("HDFC ELSS - Tax Saver Fund (An open ended equity scheme)")
    b = normalize_name("HDFC ELSS Tax Saver Fund")
    assert a == b
    assert name_similarity(a, b) == 1.0


def test_isin_shape():
    assert ISIN_RE.match("INE040A01034")
    assert not ISIN_RE.match("INE040A0103")  # 11 chars
    assert not ISIN_RE.match("inf040A01034")


def test_weight_scale_inference():
    assert _weight_scale([0.05, 0.03]) == 1.0
    assert _weight_scale([5.0, 3.0]) == 100.0
