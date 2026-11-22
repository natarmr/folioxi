"""Tests for the Nippon India AMC holdings parser."""

from __future__ import annotations

import csv
import statistics
from pathlib import Path

import pytest
from openpyxl import Workbook

from fundface.parsers.base import HOLDINGS, ISIN_RE
from fundface.parsers.base import sheet_names
from fundface.parsers.nippon import parse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "nippon.csv"
REAL = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "raw"
    / "NIPPON_monthly_portfolio_2026-10.xls"
)


def _fixture_rows() -> list[list[str]]:
    with FIXTURE.open(newline="", encoding="utf-8") as fh:
        return list(csv.reader(fh))


def _workbook(tmp_path: Path, rows: list[list[str]], *, name: str = "nippon.xlsx") -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "TST"  # Nippon sheet names are short scheme codes.
    for row in rows:
        ws.append(row)
    path = tmp_path / name
    wb.save(path)
    return path


@pytest.fixture()
def parsed(tmp_path: Path):
    return parse(_workbook(tmp_path, _fixture_rows()))


def test_contract_columns_and_equity_rows(parsed):
    assert list(parsed.columns) == HOLDINGS
    assert len(parsed) == 5

    assert sorted(parsed["isin"]) == [
        "INE111222333",
        "INE123456789",
        "INE456789123",
        "INE987654321",
        "US1234567890",
    ]
    assert set(parsed["amc"]) == {"NIPPON"}
    assert set(parsed["scheme_key"]) == {"TST"}
    assert set(parsed["scheme_name"]) == {
        "Nippon India Test Equity Fund (An open-ended equity scheme)"
    }
    assert set(parsed["source_sheet"]) == {"TST"}
    assert set(parsed["source_file"]) == {"nippon.xlsx"}
    assert parsed["source_row"].tolist() == [7, 8, 9, 11, 13]

    by_isin = parsed.set_index("isin")
    assert by_isin.at["INE123456789", "name"] == "Alpha Manufacturing Ltd"
    assert by_isin.at["INE123456789", "industry"] == "Industrials"
    assert by_isin.at["INE123456789", "quantity"] == 1000.0
    assert by_isin.at["INE123456789", "market_value_lakhs"] == 120.5
    assert by_isin.at["INE123456789", "section"] == (
        "Equity & Equity related | (a) Listed / awaiting listing on Stock Exchanges"
    )
    assert by_isin.at["INE111222333", "section"] == (
        "Equity & Equity related | (b) UNLISTED NIL NIL NIL"
    )
    assert by_isin.at["US1234567890", "section"] == (
        "Equity & Equity related | (a) Listed Foreign Securities/Overseas ETFs"
    )


def test_weight_scale(parsed):
    by_isin = parsed.set_index("isin")
    # Fixture weights are percent-style (max 5.0), so they become fractions.
    assert by_isin.at["INE123456789", "weight"] == pytest.approx(0.05)
    assert by_isin.at["INE987654321", "weight"] == pytest.approx(0.03)
    assert by_isin.at["INE456789123", "weight"] == pytest.approx(0.015)
    assert by_isin.at["INE111222333", "weight"] == pytest.approx(0.01)
    assert by_isin.at["US1234567890", "weight"] == pytest.approx(0.008)
    assert parsed["weight"].between(0, 1).all()


def test_debt_reit_derivative_excluded_and_foreign_flag(parsed):
    isins = set(parsed["isin"])
    # Debt subsection, REIT subsection and derivatives table must not leak.
    assert {"INE222333444", "INE555666777", "INE666777888"}.isdisjoint(isins)

    by_isin = parsed.set_index("isin")
    assert bool(by_isin.at["US1234567890", "is_foreign"]) is True
    for isin in ("INE123456789", "INE987654321", "INE456789123", "INE111222333"):
        assert bool(by_isin.at[isin, "is_foreign"]) is False

    # Parser output is pre-pipeline: as_of_month/scheme_id get filled later, so
    # check the contract rules that apply at this stage directly.
    assert parsed["isin"].str.fullmatch(ISIN_RE).all()
    foreign_ok = parsed["is_foreign"].astype(bool) == ~parsed["isin"].str.startswith("INE")
    assert foreign_ok.all()


def test_missing_header_raises(tmp_path: Path):
    rows = _fixture_rows()
    header = next(
        i
        for i, row in enumerate(rows)
        if any("isin" in str(c).lower() for c in row)
        and any("% to nav" in str(c).lower() for c in row)
    )
    rows[header] = []  # simulate a sheet whose header row was deleted
    path = _workbook(tmp_path, rows, name="no_header.xlsx")
    with pytest.raises(ValueError, match="header row not found"):
        parse(path)


@pytest.mark.skipif(not REAL.exists(), reason="real Nippon disclosure not present")
def test_real_file():
    df = parse(REAL)
    n_sheets = len([s for s in sheet_names(REAL) if s.strip().lower() != "index"])

    assert n_sheets == 108
    # Only 64 of the 108 sheets are equity-bearing; the other 44 are debt /
    # money-market schemes with no rows in an equity-like section.
    assert df["scheme_key"].nunique() == 64
    # The brief suggested >10,000 rows, but the actual Oct-2026 disclosure
    # yields 4,144 equity rows; even all valid-ISIN rows across every section
    # number only 6,014.  Assert the factual magnitude instead of inflating it.
    assert len(df) > 4000
    assert df["isin"].str.fullmatch(ISIN_RE).all()
    # The same stock can appear in many schemes; only (sheet, ISIN) is unique.
    assert not df.duplicated(subset=["scheme_key", "isin"]).any()
    assert df["weight"].between(0, 1).all()
    foreign_ok = df["is_foreign"].astype(bool) == ~df["isin"].str.startswith("INE")
    assert foreign_ok.all()

    sums = df.groupby("scheme_key")["weight"].sum()
    assert 0.9 < statistics.median(sums) < 1.05
