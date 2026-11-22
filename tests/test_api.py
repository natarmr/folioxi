"""Stateless POST /analyze endpoint (skips when the optional api extra is absent)."""

from __future__ import annotations

from datetime import date

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from fundface.engine import create_app  # noqa: E402
from synthetic import FakeReference, manual_portfolio, monthly_sips  # noqa: E402


def _payload():
    portfolio = manual_portfolio([
        ("FUND_A", None, monthly_sips("FUND_A", 12, 1000, date(2025, 11, 15), nav=96), "Direct"),
    ])
    return portfolio.model_dump(mode="json")


def test_analyze_returns_result_json():
    client = TestClient(create_app(lambda: FakeReference()))
    response = client.post("/analyze", json=_payload())
    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "1.0"
    assert 0 <= body["overall"] <= 99
    assert "stats" in body and "analytics" in body


def test_analyze_rejects_pii_like_payload():
    payload = _payload()
    payload["schemes"][0]["scheme_name"] = "ABCDE1234F"
    client = TestClient(create_app(lambda: FakeReference()))
    response = client.post("/analyze", json=payload)
    assert response.status_code == 400


def test_analyze_rejects_malformed_payload():
    client = TestClient(create_app(lambda: FakeReference()))
    response = client.post("/analyze", json={"not": "a portfolio"})
    assert response.status_code == 422
