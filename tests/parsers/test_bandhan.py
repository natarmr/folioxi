"""Tests for the Bandhan single-scheme holdings parser."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from fundface.parsers.base import HOLDINGS
from fundface.parsers.bandhan import parse

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
REAL_FILE = RAW / "BANDHAN_small_cap_2026-10.xlsx"


def _xlsx(tmp_path: Path) -> Path:
    book = openpyxl.Workbook()
    ws = book.active
    ws.title = "IDF271"
    ws.append(["IDF271", "Portfolio Statement as on October 31,2026"])
    ws.append(["", "Bandhan Small Cap Fund"])
    ws.append([])
    ws.append(["", "Name of the Instrument", "ISIN", "Industry / Rating",
               "Quantity", "Market/Fair Value ( Rs. in Lacs)", "% to NAV", "YTM"])
    ws.append(["", "Equity & Equity related"])
    ws.append(["", "(a) Listed / awaiting listing on Stock Exchanges"])
    ws.append(["ABC", "Alpha Ltd", "INE001A01001", "Banks", 100, 500.0, 0.05, ""])
    ws.append(["XYZ", "Beta Ltd", "INE002A01002", "Steel", 200, 500.0, 0.05, ""])
    ws.append(["", "Subtotal"])
    ws.append(["", "Debt Instruments"])
    ws.append(["DEB", "Bond Ltd", "INE003A01003", "Debt", 10, 100.0, 0.01, ""])
    ws.append(["", "GRAND TOTAL"])
    path = tmp_path / "BANDHAN_small_cap_2026-10.xlsx"
    book.save(path)
    book.close()
    return path


def test_contract_columns_and_equity_only(tmp_path: Path) -> None:
    df = parse(_xlsx(tmp_path))

    assert list(df.columns) == HOLDINGS
    assert len(df) == 2
    assert set(df["isin"]) == {"INE001A01001", "INE002A01002"}
    assert df["weight_pct"].sum() == pytest.approx(10.0)
    assert df["amc"].eq("BANDHAN").all()
    assert df["scheme_name"].eq("Bandhan Small Cap Fund").all()


def test_real_file(tmp_path: Path) -> None:
    if not REAL_FILE.exists():
        pytest.skip(f"real file not present: {REAL_FILE}")
    df = parse(REAL_FILE)
    assert len(df) > 100
    assert df["weight_pct"].sum() == pytest.approx(91.28, abs=1.0)
    assert df["isin"].str.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]").all()
    assert df["is_foreign"].sum() == 0
