"""Tests for the SBI Mutual Fund portfolio parser."""

from __future__ import annotations

import csv
from pathlib import Path

import openpyxl
import pytest

from fundface.parsers.base import HOLDINGS, ISIN_RE
from fundface.parsers import sbi

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "sbi.csv"
REAL = (
    Path(__file__).resolve().parents[2]
    / "data" / "raw" / "SBI_monthly_portfolio_2026-10.xlsx"
)

HEADER = [
    "", "", "Name of the Instrument / Issuer", "ISIN", "Rating / Industry^",
    "Quantity", "Market value (Rs. in Lakhs)", "% to AUM",
]


def _write_book(path: Path, sheets: dict[str, list[list[object]]]) -> Path:
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        ws = book.create_sheet(name)
        for row in rows:
            ws.append(row)
    book.save(path)
    book.close()
    return path


def _sheet_rows(scheme_name: str, body: list[list[object]], grand_total: float) -> list[list[object]]:
    """Mirror SBI's layout: name at r3c4, header at r6, equity then debt."""
    debt_weight = 0.5 if grand_total == 1 else 50.0
    return [
        ["", "", "", "", "", "", "", ""],
        ["", "", "SBI Mutual Fund", "007", "", "", "", ""],
        ["", "", "SCHEME NAME :", scheme_name, "", "", "", ""],
        ["", "", "PORTFOLIO STATEMENT AS ON :", "2026-10-31 00:00:00", "", "", "", ""],
        ["", "", "", "", "", "", "", ""],
        HEADER,
        ["", "", "", "", "", "", "", ""],
        ["", "", "EQUITY & EQUITY RELATED", "", "", "", "", ""],
        ["", "", "a) Listed/awaiting listing on Stock Exchanges", "", "", "", "", ""],
        ["", "", "Equity Shares", "", "", "", "", ""],
        *body,
        ["", "", "DEBT INSTRUMENTS", "", "", "", "", ""],
        ["", "", "a) Listed/awaiting listing on the stock exchanges", "", "", "", "", ""],
        ["", "900001", "Debt Security Ltd.", "INE900A01099", "Finance", "100", "10.00", debt_weight],
        ["", "", "GRAND TOTAL (AUM)", "", "", "", "1000.00", grand_total],
    ]


def test_exact_contract_columns_and_per_sheet_units(tmp_path: Path) -> None:
    """Percent (5.0 -> 0.05) and fraction (0.05 -> 0.05) sheets coexist."""
    percent_body = [
        ["", "100001", "Alpha Instruments Ltd.", "INE001A01011", "Banks", "1000", "500.00", "5.0"],
        ["", "100002", "Beta Motors Ltd.", "INE002B02022", "Automobiles", "2000", "400.00", "4.0"],
        ["", "", "Foreign Securities and /or overseas ETF", "", "", "", "", ""],
        ["", "100003", "Gamma Technologies Inc.", "US1234567890", "IT - Software", "300", "300.00", "3.0"],
        ["", "", "b) Unlisted", "", "", "", "", ""],
        # same ISIN on purpose: parsers must not aggregate duplicates
        ["", "100099", "Alpha Instruments Ltd.", "INE001A01011", "Banks", "50", "25.00", "0.25"],
    ]
    fraction_body = [
        ["", "200001", "Epsilon Alloys Ltd.", "INE004D04044", "Metals", "1000", "500.00", "0.05"],
        ["", "200002", "Zeta Foods Ltd.", "INE005E05055", "Food", "2000", "400.00", "0.04"],
    ]
    path = _write_book(tmp_path / "units.xlsx", {
        "Index": [["", "", "Index - must be skipped"]],
        "PERCENTFUND": _sheet_rows("SBI Synthetic Percent Fund", percent_body, 100),
        "FRACTIONFUND": _sheet_rows("SBI Synthetic Fraction Fund", fraction_body, 1),
    })

    df = sbi.parse(path)

    assert list(df.columns) == HOLDINGS
    assert df["amc"].eq("SBI").all()
    assert (df["source_file"] == path.name).all()
    assert set(df["scheme_key"]) == {"PERCENTFUND", "FRACTIONFUND"}
    assert set(df["scheme_name"]) == {
        "SBI Synthetic Percent Fund", "SBI Synthetic Fraction Fund",
    }

    pct = df[df["scheme_key"] == "PERCENTFUND"].sort_values("source_row")
    frac = df[df["scheme_key"] == "FRACTIONFUND"].sort_values("source_row")
    assert pct["weight"].round(6).tolist() == [0.05, 0.04, 0.03, 0.0025]
    assert frac["weight"].round(6).tolist() == [0.05, 0.04]
    assert pct["source_row"].tolist() == [11, 12, 14, 16]
    assert frac["source_row"].tolist() == [11, 12]
    assert (pct["source_sheet"] == "PERCENTFUND").all()
    assert (frac["source_sheet"] == "FRACTIONFUND").all()

    # debt subsection excluded even though it has a valid 12-char ISIN
    assert "INE900A01099" not in set(df["isin"])
    assert not df["section"].str.contains("DEBT", case=False).any()

    assert pct.loc[pct["isin"] == "US1234567890", "is_foreign"].tolist() == [True]
    assert pct.loc[pct["isin"] == "INE001A01011", "is_foreign"].tolist() == [False, False]
    # duplicates kept, not summed
    assert int((pct["isin"] == "INE001A01011").sum()) == 2
    assert df["isin"].str.fullmatch(ISIN_RE).all()
    assert df["weight"].between(0, 1.05).all()


def test_sheet_without_header_raises(tmp_path: Path) -> None:
    path = _write_book(tmp_path / "no_header.xlsx", {
        "NOHEADER": [
            ["", "", "SBI Mutual Fund", "007"],
            ["", "", "No disclosure table on this sheet", ""],
        ],
    })
    with pytest.raises(ValueError, match="header row not found"):
        sbi.parse(path)


def test_csv_fixture_mirrors_observed_structure(tmp_path: Path) -> None:
    with FIXTURE.open(newline="", encoding="utf-8") as fh:
        rows = [list(row) for row in csv.reader(fh)]
    path = _write_book(tmp_path / "from_fixture.xlsx", {"SBIALPHAEQ": rows})

    df = sbi.parse(path)

    assert list(df.columns) == HOLDINGS
    assert len(df) == 3
    assert set(df["scheme_name"]) == {"SBI Synthetic Alpha Fund"}
    assert df["weight"].round(6).tolist() == [0.05, 0.04, 0.03]
    assert df["source_row"].tolist() == [11, 12, 14]
    assert "INE003C03033" not in set(df["isin"])  # debt subsection
    assert df.loc[df["isin"] == "US1234567890", "is_foreign"].tolist() == [True]


@pytest.mark.skipif(not REAL.exists(), reason="real SBI disclosure not present")
def test_real_workbook() -> None:
    df = sbi.parse(REAL)

    assert list(df.columns) == HOLDINGS
    # The brief suggested >10,000 rows, but that is the all-AMC total: this
    # workbook has 119 scheme sheets, of which 73 carry equity holdings, and
    # the equity-only contract yields 4,377 rows.  See final report.
    assert len(df) > 4000
    assert df["source_sheet"].nunique() > 50
    assert df["isin"].str.fullmatch(ISIN_RE).all()
    assert df["weight"].between(0, 1.05).all()
    assert not df["name"].str.contains(r"reit|derivative|future|\boption", case=False).any()
    assert (df["source_file"] == REAL.name).all()
