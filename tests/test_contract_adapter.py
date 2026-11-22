"""Integration with the real shared access layer and committed curated fixtures."""

from __future__ import annotations

from datetime import date

from fundface.engine import analyze, find_pii, get_reference
from fundface.engine.ingest import portfolio_from_manual
from fundface.engine.models import ManualEntry

REF = get_reference()
AS_OF = date(2026, 10, 31)


def test_adapter_reads_only_through_contract():
    entries = REF.plan_isins()
    assert any(e.scheme_id == "PPFCF" for e in entries)
    ppfcF = next(e for e in entries if e.scheme_id == "PPFCF")
    assert "INF879O01027" in ppfcF.isins
    assert len(REF.holdings("PPFCF")) > 50


def test_contract_weights_are_converted_from_percent():
    holdings = REF.holdings("PPFCF")
    assert all(0.0 < h.weight <= 1.0 for h in holdings)
    assert sum(h.weight for h in holdings) < 1.1


def test_real_fixture_end_to_end():
    entry = ManualEntry(
        scheme_name="Parag Parikh Flexi Cap Fund",
        isin="INF879O01027",
        plan="Direct",
        units=2000.0 / 90.0,
        nav=100.0,
        purchases=[
            {"date": date(2026, 8, 15), "amount": 1000.0, "price": 90.0, "kind": "sip"},
            {"date": date(2026, 9, 15), "amount": 1000.0, "price": 90.0, "kind": "sip"},
        ],
    )
    portfolio = portfolio_from_manual([entry], REF, valuation_date=AS_OF)
    result = analyze(portfolio, REF)
    assert result.n_schemes == 1
    assert result.stats.CON is not None
    assert result.analytics.xirr.rate is not None
    assert find_pii(result.model_dump_json()) == []
    # The v1.0 fixture has no benchmark TER row, so FEE is honestly unavailable.
    if REF.benchmark_ter() is None:
        assert result.stats.FEE is None
        assert any("Total TER" in need for need in result.data_needs)
