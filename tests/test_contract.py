import pandas as pd
import pytest

from fundface.contract import (
    BENCHMARK,
    DATASETS,
    load_aliases,
    load_fund_master,
    load_holdings,
    load_manifest,
    load_nav_history,
    load_plan_isins,
    load_ter,
    validate_all,
    validate_dataset,
)
from fundface.contract.loader import ContractValidationError


@pytest.mark.parametrize("dataset", DATASETS)
def test_fixture_dataset_validates(dataset):
    # Loading already calls validate_dataset.
    df = {
        "fund_master": load_fund_master,
        "plan_isins": load_plan_isins,
        "holdings": load_holdings,
        "ter": load_ter,
        "nav_history": load_nav_history,
        "aliases": load_aliases,
    }[dataset]()
    assert len(df) > 0
    validate_dataset(dataset, df)


def test_validate_all_clean():
    assert validate_all() == {}


def test_smoke_pair_and_control_in_fixtures():
    h = load_holdings()
    assert {"PPFCF", "HDFCEQ", "HDFCSMALLF"} <= set(h["scheme_id"])
    assert (h["is_foreign"]).any()  # foreign holdings included and flagged
    assert (h["instrument_type"] == "equity").any()


def test_manifest_and_benchmark():
    m = load_manifest()
    assert m["contract_version"] == "1.0"
    assert m["benchmark"]["scheme_id"] == BENCHMARK["scheme_id"]
    assert set(m["row_counts"]) == set(DATASETS)


def test_validation_rejects_duplicate_pk():
    fm = load_fund_master(validate=False)
    bad = pd.concat([fm, fm.iloc[[0]]], ignore_index=True)
    with pytest.raises(ContractValidationError, match="duplicate primary keys"):
        validate_dataset("fund_master", bad)


def test_validation_rejects_bad_weight():
    h = load_holdings(validate=False).head(3).copy()
    h.loc[h.index[0], "weight_pct"] = 150.0
    with pytest.raises(ContractValidationError):
        validate_dataset("holdings", h)
