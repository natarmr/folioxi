"""CAS-driven watchlist is force-included outside the five-AMC top-150 screen."""

from __future__ import annotations

import pytest

from fundface.pipeline.amfi import fetch_aum
from fundface.pipeline.config import WATCHLIST
from fundface.pipeline.universe import build_universe


def test_watchlist_isin_are_in_universe_and_plan_isins():
    try:
        aum, meta = fetch_aum("2026-10")
    except Exception as exc:  # pragma: no cover - needs cached AMFI inputs
        pytest.skip(f"AMFI inputs unavailable: {type(exc).__name__}")
    cands, plans, stats = build_universe(aum, meta)

    assert stats["watchlist_added"] == len(WATCHLIST)
    for isin, mode in WATCHLIST.items():
        assert isin in set(cands["scheme_id"]), isin
        row = cands[cands["scheme_id"] == isin].iloc[0]
        assert bool(row["is_equity"]) == (mode == "holdings"), (isin, row["is_equity"])
        assert isin in set(plans["isin"].dropna()) or isin in set(plans["scheme_id"]), isin


def test_ter_join_uses_committed_aliases():
    import pandas as pd

    from fundface.pipeline.run import _ter_rows

    candidates = pd.DataFrame([{
        "scheme_id": "INF200KA11W9", "amc": "SBI",
        "scheme_name": "SBI Yield Fund", "disclosure_hint": "sbi yield fund",
    }])
    raw = pd.DataFrame([{
        "month": "2026-10", "nsdl_code": "X", "scheme_name": "SBI Dividend Yield Fund Regular",
        "plan": "Regular", "ber": 1.5, "brokerage": 0.0, "transaction_cost": 0.0,
        "statutory_levies": 0.55, "total_ter": 2.05, "amfi_code": "",
    }])
    ter, stats = _ter_rows(raw, candidates, "2026-10")
    assert len(ter) == 1
    assert ter.iloc[0]["scheme_id"] == "INF200KA11W9"
    assert stats["matched_schemes"] == 1


def test_missing_watchlist_disclosure_is_reported_not_silent(monkeypatch):
    from fundface.pipeline import run, fetchers

    monkeypatch.setattr(run, "_raw_files", lambda key, month: [])
    monkeypatch.setattr(fetchers, "discover_links", lambda *a, **k: [])
    files, manual, _ = run._discover_and_fetch("2026-10", ["BANDHAN", "ICICI"], object())
    assert not files["BANDHAN"]
    assert any("bandhanmutual.com" in step for step in manual)
    assert any("ICICI" in step and "2026-10" in step for step in manual)


def test_nav_only_funds_do_not_trigger_holdings_coverage_warnings():
    import pandas as pd

    from fundface.contract.schemas import SCHEMAS
    from fundface.pipeline.validation import validate_run

    h = pd.DataFrame(columns=list(SCHEMAS["holdings"].model.model_fields))
    m = pd.DataFrame([{
        "scheme_id": "NAVONLY1", "amc": "TATA", "scheme_name": "Gold ETF",
        "category": "Gold ETF", "subcategory": None, "is_equity": False,
        "aum_cr": 1.0, "aum_asof": pd.Timestamp("2026-09-30").date(),
        "equity_weight_sum_pct": 0.0, "residual_pct": 100.0, "is_benchmark": False,
    }], columns=list(SCHEMAS["fund_master"].model.model_fields))
    _, report = validate_run(
        month="2026-10", holdings=h, previous=None, fund_master=m,
        ter_codes=set(), nav_ids={"NAVONLY1"}, run_id="test",
        nav_history=pd.DataFrame({"date": pd.bdate_range("2025-11-01", "2026-10-31")}),
    )
    assert not any(c["check"] == "coverage_holdings" for c in report["checks"])
