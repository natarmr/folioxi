"""Daily NAV fetching and the cadence guard that blocks month-end sampling."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from fundface.pipeline import amfi
from fundface.pipeline.validation import nav_cadence_checks


class FakeNav:
    def __init__(self, max_days: int = 90):
        self.max_days = max_days
        self.calls: list[tuple[str, str, str]] = []

    def history(self, code: str, start: str, end: str):
        span = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
        assert span <= self.max_days, f"chunk too large: {span} days"
        self.calls.append((str(code), start, end))
        records = [
            {"date": start, "nav": "100.0", "Plan": "Direct Plan", "Option": "Growth Option"},
            {"date": end, "nav": "101.0", "Plan": "Direct Plan", "Option": "Growth Option"},
        ]
        return {
            "mf_name": "Fake AMC",
            "scheme_name": "Fake Fund",
            "nav_groups": [{"nav_name": "Fake Fund - Direct Plan", "historical_records": records}],
        }


class FakeClient:
    def __init__(self, nav: FakeNav):
        self.nav = nav


@pytest.fixture
def cached_interim(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(amfi, "INTERIM", tmp_path)
    return tmp_path


def test_fetches_in_bounded_chunks_and_caches(cached_interim):
    nav = FakeNav(max_days=90)
    client = FakeClient(nav)
    plans = {"119063": {"scheme_id": "BENCH_NIFTY50_HDFC_DG", "plan": "direct",
                         "option": "growth", "is_benchmark": True}}

    first, missing = amfi.fetch_nav_history(
        plans, from_date="2026-01-01", to_date="2026-04-01",
        chunk_days=90, client=client, pause=0,
    )

    assert missing == []
    assert len(nav.calls) == 2
    # 2 chunks x 2 points, with the shared boundary date deduped.
    assert len(first) == 3
    assert not first.duplicated(["date", "amfi_code"]).any()
    assert set(first["plan"]) == {"direct"}
    assert set(first["option"]) == {"growth"}
    assert first["is_benchmark"].all()

    cached, _ = amfi.fetch_nav_history(
        plans, from_date="2026-01-01", to_date="2026-04-01",
        chunk_days=90, client=client, pause=0,
    )
    assert len(nav.calls) == 2  # no extra network calls
    keys = ["amfi_code", "date"]
    assert (cached.sort_values(keys).reset_index(drop=True)
            .equals(first.sort_values(keys).reset_index(drop=True)))


def test_direct_endpoint_payload(monkeypatch):
    """The production path (no injected client) parses AMFI's envelope."""
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": {"mf_name": "X", "nav_groups": [
                {"nav_name": "Direct", "historical_records": []}
            ]}}

    monkeypatch.setattr(amfi.requests, "get", lambda *a, **k: Response())
    payload = amfi._history_payload(None, "119063", "2026-01-01", "2026-01-31")
    assert "nav_groups" in payload


def test_cadence_guard_accepts_daily_rejects_month_end():
    daily = pd.DataFrame({"date": pd.bdate_range("2025-11-01", "2026-10-31")})
    daily_check = nav_cadence_checks(daily, "2026-10")[0]
    assert daily_check["status"] == "pass"

    month_end = pd.DataFrame({"date": pd.to_datetime([
        "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31",
        "2026-04-30", "2026-05-31", "2026-06-30", "2026-07-31", "2026-08-31",
        "2026-09-30", "2026-10-31",
    ])})
    monthly_check = nav_cadence_checks(month_end, "2026-10")[0]
    assert monthly_check["status"] == "fail"
    assert monthly_check["level"] == "hard"
