"""Tests for the HDFC single-scheme holdings parser."""

from __future__ import annotations

import csv
from pathlib import Path

import openpyxl
import pytest

from fundface.parsers.base import HOLDINGS
from fundface.parsers.hdfc import parse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "hdfc.csv"
RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
XLSX_NAME = "HDFC_test_fund_2026-10.xlsx"


def _xlsx_from_fixture(tmp_path: Path, *, with_header: bool = True) -> Path:
    """Materialise the synthetic CSV fixture as a one-sheet XLSX."""
    with FIXTURE.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if not with_header:
        # Remove the only row containing both an ISIN and a '% to NAV' cell.
        rows = [r for r in rows if not any("% to nav" in c.lower() for c in r)]
    book = openpyxl.Workbook()
    ws = book.active
    ws.title = "HDFCFIX"
    for row in rows:
        ws.append(row)
    path = tmp_path / XLSX_NAME
    book.save(path)
    book.close()
    return path


def test_contract_columns_and_percent_conversion(tmp_path: Path) -> None:
    df = parse(_xlsx_from_fixture(tmp_path))

    assert list(df.columns) == HOLDINGS
    # Only the three equity rows survive: REIT and debt rows are excluded.
    assert len(df) == 3
    assert set(df["isin"]) == {"INE001A01001", "INE002A01002", "US000A1B2C03"}

    alpha = df[df["isin"] == "INE001A01001"].iloc[0]
    assert alpha["weight"] == pytest.approx(0.05)  # source 5.0 percent -> 0.05 fraction
    assert alpha["name"] == "Alpha Industries Ltd."
    assert alpha["industry"] == "Banks"
    assert alpha["quantity"] == pytest.approx(1000.0)
    assert alpha["market_value_lakhs"] == pytest.approx(500.0)
    assert alpha["section"] == "EQUITY & EQUITY RELATED | Equity"
    assert alpha["source_file"] == XLSX_NAME
    assert alpha["source_sheet"] == "HDFCFIX"
    assert alpha["amc"] == "HDFC"
    assert alpha["scheme_key"].startswith("HDFC Test Flexi Cap Fund")
    assert alpha["scheme_name"] == alpha["scheme_key"]

    # 1-based source rows of the three equity data rows in the fixture.
    assert sorted(df["source_row"].tolist()) == [8, 9, 10]
    assert df["weight"].sum() == pytest.approx(0.10)


def test_foreign_equity_included_and_flagged(tmp_path: Path) -> None:
    df = parse(_xlsx_from_fixture(tmp_path))
    foreign = df[df["isin"] == "US000A1B2C03"].iloc[0]
    domestic = df[df["isin"] == "INE001A01001"].iloc[0]
    assert bool(foreign["is_foreign"]) is True
    assert bool(domestic["is_foreign"]) is False


def test_non_equity_subsections_excluded(tmp_path: Path) -> None:
    df = parse(_xlsx_from_fixture(tmp_path))
    # These carry valid 12-char ISINs but live under a ReIT / debt subsection.
    assert not df["isin"].isin(["INE777A01019", "INE888A01028"]).any()


def test_missing_header_raises_value_error(tmp_path: Path) -> None:
    path = _xlsx_from_fixture(tmp_path, with_header=False)
    with pytest.raises(ValueError, match="header"):
        parse(path)


REAL_FILES = [
    ("HDFC_flexi_cap_fund_2026-10.xlsx", 83, 0.9543),
    ("HDFC_large_cap_fund_2026-10.xlsx", 45, 0.9607),
    ("HDFC_mid_cap_fund_2026-10.xlsx", 78, 0.9309),
    ("HDFC_multi_cap_fund_2026-10.xlsx", 117, 0.9849),
    ("HDFC_small_cap_fund_2026-10.xlsx", 88, 0.9018),
]


@pytest.mark.parametrize("name,expected_rows,expected_sum", REAL_FILES)
def test_real_files(name: str, expected_rows: int, expected_sum: float) -> None:
    path = RAW / name
    if not path.exists():
        pytest.skip(f"real file not present: {name}")
    df = parse(path)
    assert list(df.columns) == HOLDINGS
    assert len(df) == expected_rows
    assert df["weight"].sum() == pytest.approx(expected_sum, abs=1e-4)
    assert df["isin"].str.len().eq(12).all()
    assert not df.duplicated(subset=["isin"]).any()
    assert df["section"].eq("EQUITY & EQUITY RELATED | Equity").all()
