"""Scoring behaviour: transparent, bounded, and sensible on pressure cases."""

from __future__ import annotations

from fundface.engine import analyze
from fundface.engine.models import Portfolio, SchemeHolding
from fundface.engine.scoring import Stats, _archetype

from synthetic import AS_OF, FakeReference
from portfolios import CASES

RESULTS = {name: analyze(builder(), FakeReference()) for name, builder in CASES}


def test_all_stats_are_in_zero_to_99_or_none():
    for result in RESULTS.values():
        for value in result.stats.model_dump().values():
            assert value is None or 1 <= value <= 99
        assert 0 <= result.overall <= 99


def test_good_portfolio_beats_bad_overlapper():
    good = RESULTS["good_diversified"]
    bad = RESULTS["bad_overlapper"]
    assert good.stats.DIV > bad.stats.DIV + 30
    assert good.overall > bad.overall


def test_only_index_funds_get_index_hugger():
    assert RESULTS["only_index_funds"].archetype == "Index Hugger"


def test_concentrated_and_volatile_get_their_archetypes():
    assert RESULTS["concentrated"].archetype == "The Concentrator"
    assert RESULTS["volatile"].archetype == "The Rollercoaster"


def test_high_fee_is_penalised():
    assert RESULTS["high_fee"].stats.FEE < RESULTS["single_fund"].stats.FEE
    assert RESULTS["high_fee"].archetype == "The Fee Payer"


def test_brand_new_sip_has_low_dsc_and_neutral_div():
    r = RESULTS["brand_new_sip"]
    assert r.stats.DSC < 70
    assert r.stats.DIV == 60


def test_unmapped_schemes_are_reported_not_dropped():
    r = RESULTS["unmapped_scheme"]
    assert len(r.unmapped_schemes) == 1
    assert "matching" in r.unmapped_schemes[0].reason


def test_zero_value_portfolio_is_flagged():
    r = RESULTS["zero_value"]
    assert r.archetype == "No Open Holdings"
    assert all(v is None for v in r.stats.model_dump().values())


def test_tier_thresholds():
    def tier(overall):
        return (
            "icon" if overall >= 80 else "gold" if overall >= 60
            else "silver" if overall >= 40 else "bronze"
        )

    assert tier(35) == "bronze"
    assert tier(50) == "silver"
    assert tier(70) == "gold"
    assert tier(90) == "icon"


def test_composition_tag_carries_index_signal_even_for_all_rounders():
    assert RESULTS["single_index"].composition == "index_only"
    assert RESULTS["only_index_funds"].composition == "index_only"
    assert RESULTS["good_diversified"].composition == "mixed"


def test_stat_labels_warn_about_current_basket_volatility():
    labels = RESULTS["single_index"].stat_labels
    assert "historical risk" in labels["RSK"]
    assert "benchmark" in labels["RET"]


def test_archetype_priority_is_deterministic():
    p = Portfolio(
        schemes=[SchemeHolding(scheme_id=s, scheme_name=s, is_index=False) for s in "XYZ"],
        unmapped_schemes=[], valuation_date=AS_OF, source="manual",
    )
    low = Stats(DIV=10, RET=20, FEE=30, CON=35, DSC=90, RSK=95)
    assert _archetype(low, p, 50) == "The Overlapper"  # DIV beats SIP Machine
