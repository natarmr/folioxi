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
