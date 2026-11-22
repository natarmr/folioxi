"""CAS / manual ingestion: mapping, unmapped reporting, PII stripping."""

from __future__ import annotations

from datetime import date

from fundface.engine import portfolio_from_cas, portfolio_from_manual
from fundface.engine.models import ManualEntry, TxnKind

from synthetic import AS_OF, FakeReference


def _cas() -> dict:
    return {
        "data": {
            # Fields the engine must never copy into its models or output:
            "investor": {
                "name": "A Person", "pan": "ABCDE1234F",
                "email": "person@example.com", "mobile": "9876543210",
                "address": "1 Test Street",
            },
            "folios": [
                {
                    "folio": "12345678",
                    "amc": "Test AMC",
                    "schemes": [
                        {
                            "scheme": "Alpha Large Cap Fund",
                            "isin": "INF001A01",
                            "plan": "Direct",
                            "option": "Growth",
                            "transactions": [
                                {"date": "15-Nov-2025", "description": "SIP",
                                 "amount": 1000, "units": 10.0, "unit_balance": 10.0},
                                {"date": "15-Dec-2025", "description": "SIP",
                                 "amount": 1000, "units": 10.0, "unit_balance": 20.0},
                                {"date": "15-Jan-2026", "description": "Dividend Reinvestment",
                                 "amount": 500, "units": 5.0, "unit_balance": 25.0},
                                {"date": "15-Feb-2026", "description": "Redemption",
                                 "amount": 2000, "units": 20.0, "unit_balance": 5.0},
                            ],
                        }
                    ],
                },
                {
                    "folio": "87654321",
                    "schemes": [
                        {"scheme": "Mystery Fund", "isin": "INF999Z99", "transactions": []}
                    ],
                },
            ],
        }
    }


def test_cas_to_portfolio_maps_by_isin_and_reports_unmapped():
    p = portfolio_from_cas(_cas(), FakeReference(), valuation_date=AS_OF)
    assert len(p.schemes) == 1
    assert p.schemes[0].scheme_id == "FUND_A"
    assert len(p.unmapped_schemes) == 1
    assert p.unmapped_schemes[0].isin == "INF999Z99"
    assert "matching" in p.unmapped_schemes[0].reason


def test_cas_transaction_kinds_and_closing_units():
    p = portfolio_from_cas(_cas(), FakeReference(), valuation_date=AS_OF)
    kinds = [t.kind for t in p.schemes[0].transactions]
    assert kinds == [TxnKind.SIP, TxnKind.SIP, TxnKind.DIVIDEND_REINVEST, TxnKind.REDEMPTION]
    assert p.schemes[0].closing_units == 5.0
    assert p.schemes[0].value == 5.0 * 100.0


def test_cashflow_signs():
    p = portfolio_from_cas(_cas(), FakeReference(), valuation_date=AS_OF)
    flows = [t.cashflow for t in p.schemes[0].transactions]
    assert flows == [-1000.0, -1000.0, -500.0, 2000.0]


def test_no_pii_copies_into_models():
    p = portfolio_from_cas(_cas(), FakeReference(), valuation_date=AS_OF)
    blob = p.model_dump_json().lower()
    for needle in ("abcdef1234f", "person@example.com", "9876543210", "12345678", "test street"):
        assert needle not in blob


def test_alias_match_without_isin():
    entry = ManualEntry(scheme_name="alpha large cap fund", units=10.0, nav=100.0, isin=None)
    p = portfolio_from_manual([entry], FakeReference(), valuation_date=AS_OF)
    assert p.schemes[0].scheme_id == "FUND_A"


def test_casparser_style_enum_types_and_tax_rows():
    """casparser emits types like PURCHASE_SIP/SWITCH_OUT_MERGER and tax rows."""
    cas = _cas()
    txns = cas["data"]["folios"][0]["schemes"][0]["transactions"]
    txns[0]["type"] = "PURCHASE_SIP"
    txns[0].pop("description")
    txns[1]["type"] = "SWITCH_OUT_MERGER"
    txns[1].pop("description")
    txns.append({"date": "15-Mar-2026", "type": "STT_TAX", "amount": 1})
    p = portfolio_from_cas(cas, FakeReference(), valuation_date=AS_OF)
    kinds = [t.kind for t in p.schemes[0].transactions]
    assert kinds == [TxnKind.SIP, TxnKind.SWITCH_OUT, TxnKind.DIVIDEND_REINVEST, TxnKind.REDEMPTION]


def test_manual_entry_missing_mapping_is_reported():
    entry = ManualEntry(scheme_name="Unknown", units=10.0, nav=100.0, isin="INF000X00")
    p = portfolio_from_manual([entry], FakeReference(), valuation_date=AS_OF)
    assert p.schemes == []
    assert len(p.unmapped_schemes) == 1
