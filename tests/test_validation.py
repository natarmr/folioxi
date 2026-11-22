"""Validation-level tests: hard failures must never overwrite a good month."""

import pandas as pd

from fundface.contract.schemas import SCHEMAS
from fundface.pipeline.validation import (
    LEVELS, check_scheme, prepare_holdings, validate_run, write_quality_report,
)

H = list(SCHEMAS["holdings"].model.model_fields)
M = list(SCHEMAS["fund_master"].model.model_fields)


def holding(isin="INE001A01036", weight=50.0, month="2026-10", **overrides):
    row = {
        "month": month, "scheme_id": "INF179K01608", "stock_isin": isin,
        "raw_name": "Example Bank Ltd", "canonical_name": "Example Bank Ltd",
        "industry": "Banks", "weight_pct": weight, "quantity": 1.0,
        "market_value_lakhs": 1.0, "instrument_type": "equity",
        "is_foreign": not isin.startswith("INE"), "source_row": 7,
    }
    row.update(overrides)
    return row


def frame(*rows):
    return pd.DataFrame(list(rows), columns=H)


def good_frame(weight=50.0, month="2026-10"):
    return frame(holding(weight=weight, month=month),
                 holding(isin="INE002A01018", name="Steel", weight=45.0, month=month))


def master():
    row = {
        "scheme_id": "INF179K01608", "amc": "HDFC", "scheme_name": "HDFC Flexi Cap Fund",
        "category": "Flexi Cap Fund", "subcategory": None, "is_equity": True,
        "aum_cr": 1000.0, "aum_asof": pd.Timestamp("2026-09-30").date(),
        "equity_weight_sum_pct": 95.0, "residual_pct": 5.0, "is_benchmark": False,
    }
    return pd.DataFrame([row], columns=M)


def test_levels_recorded():
    assert LEVELS["weight_sum"] == "hard"
    assert LEVELS["isin_format"] == "hard"
    assert LEVELS["row_drift"] == "warn"


def test_good_and_bad_schemes():
    checks, hard = check_scheme(good_frame())
    assert not hard and all(c["status"] == "pass" for c in checks)
    checks, hard = check_scheme(frame(holding(weight=110.0)))
    assert hard and any(c["check"] == "weight_sum" for c in checks)
    checks, hard = check_scheme(frame(holding(isin="BAD")))
    assert hard and any(c["check"] == "isin_format" for c in checks)


def test_row_drift_is_warn():
    checks, hard = check_scheme(good_frame(), prev_count=20)
    drift = next(c for c in checks if c["check"] == "row_drift")
    assert not hard and drift["status"] == "warn" and drift["level"] == "warn"


def test_duplicate_isin_is_aggregated():
    prepared, dupes = prepare_holdings(frame(holding(weight=40.0), holding(weight=30.0)), month="2026-10")
    assert dupes == 1
    assert len(prepared) == 1
    assert prepared.iloc[0]["weight_pct"] == 70.0


def test_nonpositive_weights_are_dropped():
    prepared, _ = prepare_holdings(frame(holding(weight=-1.0), holding(weight=0.0)), month="2026-10")
    assert prepared.empty


def test_bad_month_keeps_previous_data(tmp_path):
    previous = good_frame(month="2026-09")
    bad = good_frame(weight=101.0)
    clean, report = validate_run(
        month="2026-10", holdings=bad, previous=previous, fund_master=master(),
        ter_codes={"INF179K01608"}, nav_ids={"INF179K01608"}, run_id="test",
    )
    assert len(clean) == 2
    assert set(clean["month"]) == {"2026-09"}
    assert "INF179K01608" in report["hard_failed_schemes"]
    write_quality_report(report, tmp_path)
    assert (tmp_path / "quality_report.json").exists()
    assert (tmp_path / "quality_report.md").exists()


def test_missing_coverage_warns():
    clean, report = validate_run(
        month="2026-10", holdings=good_frame(), previous=None, fund_master=master(),
        ter_codes=set(), nav_ids=set(), run_id="test",
    )
    checks = {(c["scheme_id"], c["check"]): c for c in report["checks"]}
    assert checks[("INF179K01608", "coverage_ter")]["status"] == "warn"
    assert checks[("INF179K01608", "coverage_nav")]["status"] == "warn"
