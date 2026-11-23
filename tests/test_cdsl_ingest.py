"""CDSL/NSDL holdings CAS: additive ingest, with RET/DSC honestly unavailable."""

from __future__ import annotations

from datetime import date

from fundface.engine import analyze, find_pii, portfolio_from_cdsl_cas
from synthetic import AS_OF, FakeReference, PLAN_ISINS, NAV_LATEST


class AmfiFake(FakeReference):
    """The real contract adapter supplies AMFI codes; the base fake does not."""

    def plan_isins(self):
        return [
            entry.model_copy(update={
                "amfi_codes": ["119063"] if entry.scheme_id == "FUND_A" else [],
            })
            for entry in PLAN_ISINS
        ]


def _statement() -> dict:
    return {
        "data": {
            "file_type": "CDSL",
            "accounts": [{
                "mutual_funds": [
                    {"name": "Alpha Large Cap Fund", "isin": "INF001A01",
                     "amfi": "119063", "balance": "10.5", "nav": "101.0"},
                    {"name": "Unknown Fund", "isin": "INF999Z99",
                     "amfi": "999999", "balance": "1", "nav": "10"},
                ],
                "equities": [{"name": "Ignored Stock", "isin": "INE001A01001"}],
                "bonds": [],
            }],
        }
    }


def test_cdsl_maps_by_amfi_and_values_holdings():
    ref = AmfiFake()
    portfolio = portfolio_from_cdsl_cas(_statement(), ref, valuation_date=AS_OF)

    assert portfolio.source == "cdsl"
    assert len(portfolio.mapped_schemes) == 1
    assert len(portfolio.unmapped_schemes) == 1
    scheme = portfolio.mapped_schemes[0]
    assert scheme.scheme_id == "FUND_A"
    assert scheme.closing_units == 10.5
    assert scheme.value == 10.5 * NAV_LATEST["FUND_A"]  # reference NAV wins
    assert any("demat equity" in w for w in portfolio.warnings)
    assert any("no transaction tape" in w for w in portfolio.warnings)


def test_cdsl_scores_available_stats_and_flags_return_gap():
    ref = AmfiFake()
    portfolio = portfolio_from_cdsl_cas(_statement(), ref, valuation_date=AS_OF)
    result = analyze(portfolio, ref)

    assert result.stats.RET is None
    assert result.stats.DSC == 0
    assert result.stats.DIV is not None
    assert result.stats.CON is not None
    assert result.stats.FEE is not None
    assert result.stats.RSK is not None
    assert any("RET" in need for need in result.data_needs)
    assert find_pii(result.model_dump_json()) == []
