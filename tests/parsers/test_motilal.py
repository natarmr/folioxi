"""Tests for the Motilal Oswal monthly portfolio parser."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from fundface.parsers.base import HOLDINGS
from fundface.parsers.motilal import parse

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
REAL_FILE = RAW / "MOTILAL_monthly_portfolio_2026-10.xlsx"


def _xlsx(tmp_path: Path) -> Path:
    book = openpyxl.Workbook()
    index = book.active
    index.title = "Index"
    index.append(["Scheme", "Sheet"])
    index.append(["Motilal Oswal Large and Midcap Fund", "YO20"])
    sheet = book.create_sheet("YO20")
    for row in [
        ["Back to Index"],
        ["Motilal Oswal Asset Management Company"],
        [],
        ["MONTHLY PORTFOLIO STATEMENT AS ON OCTOBER 31, 2026"],
        [],
        [],
        [],
        ["Motilal Oswal Large and Midcap Fund"],
        [],
        ["Sr. No.", "Name of the Instrument", "ISIN", "Industry*", "Quantity",
         "Market/Fair Value (Rs. in Lakhs)", "% to Net Assets"],
        ["(A)", "Equity & Equity related"],
        ["(a)", "Listed / awaiting listing on Stock Exchanges"],
        ["1", "Alpha Ltd", "INE001A01001", "Banks", 100, 500.0, 0.05],
        ["2", "Beta Ltd", "INE002A01002", "Steel", 200, 500.0, 0.05],
        ["Sub Total"],
        ["Total"],
        ["(B)", "Money Market Instruments"],
        ["1", "Triparty Repo", "INE003A01003", "Repo", 10, 100.0, 0.01],
        ["GRAND TOTAL"],
    ]:
        sheet.append(row)
    path = tmp_path / "MOTILAL_monthly_portfolio_2026-10.xlsx"
    book.save(path)
    book.close()
    return path


def test_contract_columns_and_equity_only(tmp_path: Path) -> None:
    df = parse(_xlsx(tmp_path))

    assert list(df.columns) == HOLDINGS
    assert len(df) == 2
    assert set(df["isin"]) == {"INE001A01001", "INE002A01002"}
    assert df["weight_pct"].sum() == pytest.approx(10.0)
    assert df["amc"].eq("MOTILAL").all()
    assert df["scheme_key"].eq("Motilal Oswal Large and Midcap Fund").all()


def test_real_file_has_both_watchlist_schemes() -> None:
    if not REAL_FILE.exists():
        pytest.skip(f"real file not present: {REAL_FILE}")
    df = parse(REAL_FILE)
    for name, expected in (("Large and Midcap", 98.2), ("Defence Index", 100.06)):
        rows = df[df["scheme_key"].str.contains(name, case=False, na=False)]
        assert len(rows) > 10
        assert rows["weight_pct"].sum() == pytest.approx(expected, abs=1.0)
