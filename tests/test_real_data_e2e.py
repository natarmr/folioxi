"""End-to-end engine run against the real curated reference bundle.

Opt-in: set DATA_ROOT to a curated month directory, e.g.

    DATA_ROOT=/path/to/data/curated uv run pytest tests/test_real_data_e2e.py

The always-on regression tests in Track A defend the data fixes without network
or raw files. This test proves the *join and the scores* on real curated data,
where month-end NAV sampling and the HDFC equal-weight scale bug used to distort
RET and RSK silently.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("DATA_ROOT"),
    reason="real-data E2E needs DATA_ROOT pointing at a curated month parent",
)

MONTH = "2026-10"
VALUATION = date(2026, 10, 31)
SCHEME_IDS = ("INF179K01608", "INF879O01019")


def test_engine_on_real_curated_data() -> None:
    from fundface.contract import (
        load_fund_master,
        load_holdings,
        load_nav_history,
        validate_all,
    )
    from fundface.engine import analyze, find_pii
    from fundface.engine.contract_adapter import ContractReference
    from fundface.engine.ingest import portfolio_from_manual
    from fundface.engine.models import ManualEntry

    root = Path(os.environ["DATA_ROOT"])
    assert (root / MONTH / "nav_history.parquet").exists(), root
    assert validate_all(MONTH) == {}

    master = load_fund_master(MONTH)
    holdings = load_holdings(MONTH)
    nav = load_nav_history(MONTH)
    assert len(master) >= 150
    assert master["is_benchmark"].sum() == 1

    # Regression: NAV must be a daily trading series, not 25 month ends.
    end = pd.Timestamp(VALUATION)
    recent = nav[(pd.to_datetime(nav["date"]) >= end - pd.Timedelta(days=365))
                 & (pd.to_datetime(nav["date"]) <= end)]
    assert recent["date"].nunique() >= 200

    # Regression: HDFC NIFTY 100 Equal Weight must sum to ~100%, not 9,975%.
    ew = holdings[holdings["scheme_id"] == "INF179KC1CB9"]
    assert len(ew) == 100
    assert ew["weight_pct"].sum() == pytest.approx(99.75, abs=1.0)

    reference = ContractReference(MONTH)
    assert reference.benchmark_ter() is not None
    assert len(reference.benchmark_nav_history(date(2026, 8, 1), VALUATION)) >= 40

    entries = []
    for sid in SCHEME_IDS:
        row = master[master["scheme_id"] == sid].iloc[0]
        entries.append(ManualEntry(
            scheme_name=row["scheme_name"],
            units=1.0,
            purchases=[
                {"date": "2026-08-15", "amount": 100.0, "price": 90.0, "kind": "sip"},
                {"date": "2026-09-15", "amount": 100.0, "price": 95.0, "kind": "sip"},
            ],
        ))
    portfolio = portfolio_from_manual(entries, reference, valuation_date=VALUATION)
    assert not portfolio.unmapped_schemes, portfolio.unmapped_schemes
    assert len(portfolio.mapped_schemes) == len(SCHEME_IDS)

    result = analyze(portfolio, reference)
    assert result.stats.FEE is not None
    assert result.stats.DIV is not None
    assert result.stats.CON is not None
    assert result.stats.RSK is not None
    assert result.analytics.volatility.daily_obs >= 200
    assert result.analytics.fees.benchmark_ter is not None
    assert result.analytics.fees.benchmark_ter == pytest.approx(0.0029)
    assert find_pii(result.model_dump_json()) == []
