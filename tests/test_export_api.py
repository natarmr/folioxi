"""Stateless export endpoints (skip when the optional api extra is absent)."""

from __future__ import annotations

from datetime import date

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("PIL")
pytest.importorskip("reportlab")

from fastapi.testclient import TestClient  # noqa: E402

from fundface.engine import analyze, create_app  # noqa: E402
from synthetic import FakeReference, manual_portfolio, monthly_sips  # noqa: E402


def _result_payload() -> dict:
    portfolio = manual_portfolio([
        ("FUND_A", None, monthly_sips("FUND_A", 12, 1000, date(2025, 11, 15), nav=96), "Direct"),
    ])
    return analyze(portfolio, FakeReference()).model_dump(mode="json")


def _client() -> TestClient:
    return TestClient(create_app(lambda: FakeReference()))


def test_export_card_returns_png_attachment():
    response = _client().post("/export/card", json=_result_payload())
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert "attachment" in response.headers["content-disposition"]
    assert "foliox-card-" in response.headers["content-disposition"]
    assert ".png" in response.headers["content-disposition"]


def test_export_report_returns_pdf_attachment():
    response = _client().post("/export/report", json=_result_payload())
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF-")
    assert "attachment" in response.headers["content-disposition"]
    assert "foliox-report-" in response.headers["content-disposition"]
    assert ".pdf" in response.headers["content-disposition"]


def test_export_rejects_pii_like_payload():
    payload = _result_payload()
    payload["archetype"] = "ABCDE1234F"
    response = _client().post("/export/card", json=payload)
    assert response.status_code == 400


def test_export_rejects_malformed_payload():
    response = _client().post("/export/report", json={"not": "a result"})
    assert response.status_code == 422


def test_export_is_stateless_across_calls():
    client = _client()
    payload = _result_payload()
    first = client.post("/export/card", json=payload).content
    second = client.post("/export/card", json=payload).content
    assert first == second
