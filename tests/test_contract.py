"""Deliberately corrupted inputs must fail the official contract validator."""

import pandas as pd
import pytest

from fundface.contract import ContractValidationError, validate_dataset
from fundface.contract.schemas import SCHEMAS

H = list(SCHEMAS["holdings"].model.model_fields)


def good_holding(**overrides):
    row = {
        "month": "2026-10", "scheme_id": "INF179K01608", "stock_isin": "INE001A01036",
        "raw_name": "Example Bank Ltd", "canonical_name": "Example Bank Ltd",
        "industry": "Banks", "weight_pct": 9.28, "quantity": 100.0,
        "market_value_lakhs": 500.0, "instrument_type": "equity",
        "is_foreign": False, "source_row": 7,
    }
    row.update(overrides)
    return pd.DataFrame([row], columns=H)


def test_good_row_passes():
    validate_dataset("holdings", good_holding())


@pytest.mark.parametrize("column,value", [
    ("weight_pct", 0.0),                 # must be > 0
    ("weight_pct", 101.0),               # out of range
    ("weight_pct", "bad"),               # non-numeric
    ("instrument_type", "bond"),         # not an allowed enum
])
def test_corrupted_holdings_fail(column, value):
    df = good_holding()
    df[column] = df[column].astype(object)
    df.loc[0, column] = value
    with pytest.raises(ContractValidationError):
        validate_dataset("holdings", df)


def test_foreign_row_passes_contract():
    # The ISIN-flag consistency rule is a Track A hard check (test_validation.py),
    # not part of the shared row-level validator.
    validate_dataset("holdings", good_holding(stock_isin="US0378331005",
                                              instrument_type="foreign", is_foreign=True))


def test_duplicate_primary_key_fails():
    with pytest.raises(ContractValidationError, match="duplicate"):
        validate_dataset("holdings", pd.concat([good_holding(), good_holding()], ignore_index=True))


def test_missing_column_fails():
    with pytest.raises(ContractValidationError, match="missing"):
        validate_dataset("holdings", good_holding().drop(columns=["canonical_name"]))


def test_unknown_dataset_fails():
    with pytest.raises(ContractValidationError, match="unknown"):
        validate_dataset("not_a_dataset", good_holding())
