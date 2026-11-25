"""Integration with the real shared access layer and committed curated fixtures."""

from __future__ import annotations

from datetime import date

from fundface.engine import analyze, find_pii, get_reference
from fundface.engine.ingest import portfolio_from_manual
from fundface.engine.models import ManualEntry

REF = get_reference()
AS_OF = date(2026, 10, 31)


PPFAS_ISIN = "INF879O01027"


def _ppfas_scheme_id() -> str:
    # The committed fixtures use "PPFCF"; the real curated month uses the AMFI
    # scheme id. Resolve by the public ISIN so the test works on either root.
    matches = [e for e in REF.plan_isins() if PPFAS_ISIN in e.isins]
    assert matches, f"no scheme maps to {PPFAS_ISIN}"
    return matches[0].scheme_id


def test_adapter_loads_datasets_lazily():
    from fundface.engine.contract_adapter import ContractReference

    ref = ContractReference("2026-10")
    assert ref._cache == {}
    ref.plan_isins()
    assert set(ref._cache) == {"aliases", "fund_master", "plan_isins"}
    assert "nav_history" not in ref._cache


def test_adapter_reads_only_through_contract():
    sid = _ppfas_scheme_id()
    assert len(REF.holdings(sid)) > 10


def test_contract_weights_are_converted_from_percent():
    holdings = REF.holdings(_ppfas_scheme_id())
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
    # Contract 1.0.1 supplies the benchmark TER, so the relative analytic is
    # populated while the FEE stat remains scored on absolute TER.
    assert REF.benchmark_ter() is not None
    assert result.stats.FEE is not None
    assert result.analytics.fees.excess_ter is not None
