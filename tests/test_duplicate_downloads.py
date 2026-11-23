"""Regressions for the duplicate-download bug that inflated HDFC weights."""

from __future__ import annotations

import shutil
from pathlib import Path

import openpyxl
import pandas as pd

from fundface.pipeline.run import _parse_files, dedupe_holdings


def _simple_hdfc_xlsx(path: Path) -> Path:
    book = openpyxl.Workbook()
    ws = book.active
    ws.title = "HDFCFIX"
    ws.append(["HDFC Test Flexi Cap Fund"] * 8)
    ws.append(["Portfolio as on 31-Oct-2026"] * 8)
    ws.append([])
    ws.append([])
    ws.append(["", "ISIN", "Coupon (%)", "Name Of the Instrument", "Industry /Rating",
               "Quantity", "Market/Fair Value (Rs. in Lacs.)", "% to NAV"])
    ws.append(["", "EQUITY & EQUITY RELATED"] + [""] * 6)
    ws.append(["", "Equity"] + [""] * 6)
    ws.append(["", "INE001A01001", "", "Alpha Industries Ltd.", "Banks", 1000, 500.0, 5.0])
    ws.append(["", "INE002A01002", "", "Beta Steel Ltd.", "Steel", 2000, 500.0, 5.0])
    book.save(path)
    book.close()
    return path


def test_identical_downloads_are_parsed_once(tmp_path: Path) -> None:
    first = _simple_hdfc_xlsx(tmp_path / "HDFC_monthly_fund_2026-10.xlsx")
    second = tmp_path / "HDFC_legacy_copy_fund_2026-10.xlsx"
    shutil.copy(first, second)

    frames, stats = _parse_files("HDFC", [first, second])

    assert stats["files"] == 2
    assert stats["duplicate_files_skipped"] == 1
    assert stats["parsed"] == 1
    assert len(frames) == 1
    assert frames[0]["weight_pct"].sum() == 10.0


def test_cross_file_same_isin_keeps_first_row() -> None:
    holdings = pd.DataFrame([
        {"scheme_id": "S1", "stock_isin": "INE001A01001", "weight_pct": 5.0},
        {"scheme_id": "S1", "stock_isin": "INE001A01001", "weight_pct": 5.0},
        {"scheme_id": "S1", "stock_isin": "INE002A01002", "weight_pct": 4.0},
    ])

    clean, dropped = dedupe_holdings(holdings)

    assert dropped == 1
    assert len(clean) == 2
    assert clean["weight_pct"].sum() == 9.0
