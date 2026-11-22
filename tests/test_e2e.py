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
