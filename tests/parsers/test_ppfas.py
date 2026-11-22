"""Tests for the PPFAS BIFF .xls parser."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
import openpyxl

from fundface.parsers.base import HOLDINGS, ISIN_RE
from fundface.parsers.ppfas import parse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "ppfas.csv"
REAL = (
    Path(__file__).resolve().parents[2]
    / "data" / "raw" / "PPFAS_monthly_portfolio_2026-10.xls"
)


def _fixture_rows() -> list[list[str]]:
    with FIXTURE.open(newline="", encoding="utf-8") as fh:
        return [[cell.strip() for cell in row] for row in csv.reader(fh)]


def _write_biff(path: Path, rows: list[list[str]], sheet: str = "PPFCF") -> Path:
    """Build the real PPFAS shape: XLSX bytes saved with an .xls extension."""
    book = openpyxl.Workbook()
    ws = book.active
    ws.title = sheet
    for row in rows:
        ws.append(row)
    book.save(path)
    return path


@pytest.fixture()
def biff(tmp_path: Path) -> Path:
    return _write_biff(tmp_path / "PPFAS_test.xls", _fixture_rows())


def test_contract_columns_and_scheme_metadata(biff: Path) -> None:
    df = parse(biff)
    assert list(df.columns) == HOLDINGS
    assert set(df["amc"]) == {"PPFAS"}
    assert set(df["scheme_key"]) == {"PPFCF"}
    assert set(df["scheme_name"]) == {
        "Parag Parikh Sample Equity Fund (An open-ended equity scheme)"
    }
    assert set(df["source_file"]) == {biff.name}
    assert set(df["source_sheet"]) == {"PPFCF"}


def test_equity_sections_kept_non_equity_excluded(biff: Path) -> None:
    df = parse(biff)
    names = set(df["name"])
    assert {"Alpha Banking Limited", "Beta Power Corporation"} <= names
    assert {"Epsilon Technologies Inc", "Zeta Media Corp"} <= names
    assert "Delta Office Parks REIT" not in names
    assert "Eta Bank Deposit 18-12-2026" not in names
    assert "Theta Bank November 2026 Future" not in names
    assert not any("Reit" in s for s in df["section"])
    assert not any(s.startswith("Money Market") for s in df["section"])
    assert df["weight"].gt(0).all()
    assert set(df.loc[df["isin"].str.startswith("INE"), "is_foreign"]) == {False}
    assert set(df.loc[~df["isin"].str.startswith("INE"), "is_foreign"]) == {True}


def test_weight_scale_rows_isin_and_source_row(biff: Path) -> None:
    df = parse(biff)
    assert len(df) == 4  # 2 listed + 2 foreign; REIT / CD / future dropped
    assert df["weight"].between(0, 1).all()
    assert df.loc[df["name"] == "Alpha Banking Limited", "weight"].item() == pytest.approx(0.0749)
    assert df.loc[df["name"] == "Epsilon Technologies Inc", "weight"].item() == pytest.approx(0.0306)
    assert df["isin"].str.fullmatch(ISIN_RE).all()
    assert df["isin"].str.len().eq(12).all()
    assert not df.duplicated(subset=["scheme_key", "isin"]).any()
    listed = df.loc[df["name"] == "Alpha Banking Limited"].iloc[0]
    foreign = df.loc[df["name"] == "Epsilon Technologies Inc"].iloc[0]
    assert listed["source_row"] == 7
    assert foreign["source_row"] == 14
    assert listed["section"].startswith("Equity & Equity related |")
    assert foreign["section"].startswith("Equity & Equity related Foreign Investments |")


def test_sheet_without_header_raises(tmp_path: Path) -> None:
    path = _write_biff(
        tmp_path / "no_header.xls",
        [["", "Parag Parikh Sample Fund"], ["", "Monthly Portfolio Statement"]],
        sheet="NOHEADER",
    )
    with pytest.raises(ValueError, match="header"):
        parse(path)


def test_real_workbook() -> None:
    """Sanity-check the shipped disclosure when it is available."""
    if not REAL.exists():
        pytest.skip(f"real disclosure not present: {REAL}")
    df = parse(REAL)
    # 309 equity rows: the 301 from the EDA parser plus 8 sub-0.01% arbitrage
    # positions printed as "$0.00%".  The whole workbook holds only 543 rows
    # with a valid ISIN and a weight, so >1000 would be impossible here.
    assert len(df) > 300
    # The 7th sheet (PPLF, the liquid fund) holds only debt/money-market rows.
    assert 6 <= df["scheme_key"].nunique() <= 7
    assert df["isin"].str.fullmatch(ISIN_RE).all()
    assert df["isin"].str.len().eq(12).all()
    assert df["weight"].between(0, 1).all()
    assert not any("Reit" in s for s in df["section"])
    assert not df["name"].str.contains("REIT", case=False).any()
    foreign = df[df["is_foreign"]]
    assert len(foreign) == 4
    assert all("Foreign Investments" in s for s in foreign["section"])
    assert not df.duplicated(subset=["scheme_key", "isin"]).any()
