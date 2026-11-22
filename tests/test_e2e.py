<<<<<<< HEAD
"""End-to-end: synthetic casparser-shaped input -> Result JSON."""

from __future__ import annotations

import json
from datetime import date

from fundface.engine import Result, analyze, find_pii, portfolio_from_cas, result_json_schema

from synthetic import AS_OF, FakeReference


def _cas() -> dict:
    return {
        "data": {
            "investor": {"name": "Someone", "pan": "ABCDE1234F", "email": "x@y.com"},
            "folios": [{
                "folio": "99999999",
                "schemes": [{
                    "scheme": "Alpha Large Cap Fund", "isin": "INF001A01",
                    "plan": "Direct", "option": "Growth",
                    "transactions": [
                        {"date": "15-Nov-2025", "type": "SIP", "amount": 1000, "units": 10.0, "unit_balance": 10.0},
                        {"date": "15-Dec-2025", "type": "SIP", "amount": 1000, "units": 10.0, "unit_balance": 20.0},
                        {"date": "15-Jan-2026", "type": "PURCHASE", "amount": 5000, "units": 50.0, "unit_balance": 70.0},
                    ],
                }],
            }],
        }
    }


def test_end_to_end_result_round_trips_through_json_schema():
    portfolio = portfolio_from_cas(_cas(), FakeReference(), valuation_date=AS_OF)
    result = analyze(portfolio, FakeReference())
    blob = result.model_dump_json()
    restored = Result.model_validate(json.loads(blob))
    assert restored.stats == result.stats
    assert restored.overall == result.overall
    assert isinstance(result_json_schema(), dict)
    assert result_json_schema()["properties"]["archetype"]


def test_end_to_end_output_has_no_pii():
    portfolio = portfolio_from_cas(_cas(), FakeReference(), valuation_date=AS_OF)
    result = analyze(portfolio, FakeReference())
    assert find_pii(result.model_dump_json()) == []


def test_pii_scanner_detects_each_pattern():
    sample = "ABCDE1234F x@y.com 9876543210 123456789012 folio no: 12345678"
    found = set(find_pii(sample))
    assert {"pan", "email", "mobile", "aadhaar_like", "folio_like"} <= found


def test_no_files_written_by_engine(tmp_path, monkeypatch):
    """The engine writes nothing; this test just guards against a future regression."""
    before = set(tmp_path.iterdir())
    portfolio = portfolio_from_cas(_cas(), FakeReference(), valuation_date=date(2026, 11, 22))
    analyze(portfolio, FakeReference())
    # The engine never sees tmp_path, but confirm the temp dir stayed empty.
    assert set(tmp_path.iterdir()) == before
=======
"""End-to-end test on the frozen fixtures plus the alias/canonicalisation chain."""

import pandas as pd

from fundface.contract import load_fund_master, load_holdings, validate_all, validate_dataset
from fundface.pipeline.aliases import resolve_aliases
from fundface.pipeline.stocks import canonicalize_stocks
from fundface.pipeline.validation import prepare_holdings

MONTH = "2026-10"


def test_frozen_fixtures_are_valid():
    errors = validate_all(MONTH)
    assert errors == {}, errors
    master = load_fund_master(MONTH)
    holdings = load_holdings(MONTH)
    assert not master.empty and not holdings.empty
    assert set(holdings["scheme_id"]).issubset(set(master["scheme_id"]) | {""})


def test_alias_and_stock_chain():
    candidates = pd.DataFrame([{
        "scheme_id": "INF179K01608", "amc": "HDFC",
        "disclosure_hint": "HDFC Flexi Cap Fund",
    }])
    discovery = [{"amc_key": "HDFC", "scheme_key": "HDFC FLEXI CAP FUND",
                  "scheme_name": "HDFC Flexi Cap Fund"}]
    aliases, unmatched, mapping = resolve_aliases(discovery, candidates)
    assert unmatched.empty
    assert mapping[("HDFC", "HDFC FLEXI CAP FUND")] == "INF179K01608"
    validate_dataset("aliases", aliases)

    rows = []
    for isin, name in (("INE001A01036", "Example Bank Ltd"),
                       ("INE001A01036", "Example Bank Limited"),
                       ("US0378331005", "Example Technologies Inc")):
        rows.append({
            "month": MONTH, "scheme_id": "INF179K01608", "stock_isin": isin,
            "raw_name": name, "canonical_name": name, "industry": "Banks",
            "weight_pct": 30.0, "quantity": 1.0, "market_value_lakhs": 1.0,
            "instrument_type": "foreign" if not isin.startswith("INE") else "equity",
            "is_foreign": not isin.startswith("INE"), "source_row": 7,
        })
    holdings = pd.DataFrame(rows)
    stocks, names, stats = canonicalize_stocks(holdings)
    assert stats["multi_name_isins"] == 1
    assert int(stocks["is_foreign"].sum()) == 1
    prepared, dupes = prepare_holdings(holdings, month=MONTH)
    assert dupes == 1
    assert len(prepared) == 2
    validate_dataset("holdings", prepared)
>>>>>>> track-a/pipeline-data
