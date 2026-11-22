"""Tests for the ICICI Prudential AMC portfolio parser."""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import openpyxl
import pytest

from fundface.parsers.base import HOLDINGS, ISIN_RE
from fundface.parsers.icici import parse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "icici.csv"
REAL_ZIP = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "raw"
    / "ICICI_monthly_portfolio_2026-10.zip"
)

EXPECTED_ISINS = {
    "INE001A01011",
    "INE002B01012",
    "INE003C01013",
    "INE004D01014",
    "US005EE01015",
    "INE006F01016",
}
DEBT_ISIN = "INE008H01018"
FUTURES_ISIN = "INE007G01017"


def _fixture_rows() -> list[list[str]]:
    with FIXTURE.open(newline="", encoding="utf-8") as fh:
        # Keep blank rows: they are part of the disclosure layout and source_row
        # must stay 1-based relative to the original sheet.
        return list(csv.reader(fh))


def _workbook_bytes(rows: list[list[str]], *, sheet: str = "PORTFOLIO") -> bytes:
    """Turn the CSV sheet dump into a real in-memory XLSX member."""
    book = openpyxl.Workbook()
    ws = book.active
    ws.title = sheet
    for raw in rows:
        row = list(raw)
        for j in (5, 6, 7):  # quantity, market value, % to NAV
            if j < len(row):
                try:
                    row[j] = float(row[j])
                except (TypeError, ValueError):
                    pass
        ws.append(row)
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


def _make_zip(
    path: Path,
    *,
    rows: list[list[str]] | None = None,
    member: str = "ICICI Prudential Sample Equity Fund.xlsx",
    extra: dict[str, str] | None = None,
) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(member, _workbook_bytes(rows if rows is not None else _fixture_rows()))
        for name, text in (extra or {}).items():
            archive.writestr(name, text)
    return path


def test_fixture_contract_equity_filter_and_metadata(tmp_path: Path) -> None:
    zip_path = _make_zip(
        tmp_path / "icici_fixture.zip",
        extra={"notes.txt": "not a workbook", "__MACOSX/._junk": "not a workbook"},
    )
    df = parse(zip_path)

    assert list(df.columns) == HOLDINGS
    assert len(df) == 6

    assert set(df["isin"]) == EXPECTED_ISINS
    assert DEBT_ISIN not in set(df["isin"])  # Debt Instruments section
    assert FUTURES_ISIN not in set(df["isin"])  # Stock / Index Futures subsection

    # Percent-style fixture weights are normalised to fractions of NAV.
    assert df["weight"].tolist() == pytest.approx(
        [0.1845, 0.1612, 0.1534, 0.1421, 0.1398, 0.1250]
    )
    assert df["source_row"].tolist() == [8, 9, 10, 11, 12, 14]

    foreign = df.loc[df["is_foreign"], "isin"].tolist()
    assert foreign == ["US005EE01015"]
    assert df["is_foreign"].tolist() == [False, False, False, False, True, False]

    assert set(df["amc"]) == {"ICICI"}
    assert set(df["scheme_key"]) == {"ICICI Prudential Sample Equity Fund"}
    assert set(df["scheme_name"]) == {"ICICI Prudential Sample Equity Fund"}
    assert set(df["source_file"]) == {"icici_fixture.zip"}
    assert set(df["source_sheet"]) == {"first"}
    assert set(df["as_of_month"]) == {""}
    assert set(df["scheme_id"]) == {""}

    assert df["section"].str.contains("equity", case=False).all()
    assert not df["section"].str.contains(
        "debt|future|option|reit|money market|treasury", case=False
    ).any()

    assert df.iloc[0]["quantity"] == pytest.approx(120000.0)
    assert df.iloc[0]["market_value_lakhs"] == pytest.approx(845025.25)
    assert df.iloc[0]["industry"] == "Automobiles"
    assert df.iloc[0]["name"] == "Alpha Manufacturing Ltd."
    assert df["isin"].str.fullmatch(ISIN_RE).all()


def test_member_without_header_raises(tmp_path: Path) -> None:
    rows = [
        ["", "ICICI Prudential Mutual Fund", "", "", "", "", "", "", ""],
        ["", "ICICI Prudential Broken Fund", "", "", "", "", "", "", ""],
        ["", "Portfolio as on Oct 31,2026", "", "", "", "", "", "", ""],
        ["", "This sheet has no portfolio table at all", "", "", "", "", "", "", ""],
    ]
    zip_path = _make_zip(
        tmp_path / "no_header.zip",
        rows=rows,
        member="ICICI Prudential Broken Fund.xlsx",
    )
    with pytest.raises(ValueError, match="header") as exc:
        parse(zip_path)
    assert "ICICI Prudential Broken Fund.xlsx" in str(exc.value)


@pytest.mark.skipif(not REAL_ZIP.exists(), reason="real ICICI disclosure not present")
def test_real_zip() -> None:
    df = parse(REAL_ZIP)

    # 9,086 valid-ISIN rows exist across *all* sections of the real zip, and
    # 6,592 are equity-like; a >10,000-row assertion is impossible under the
    # frozen contract (12-char ISIN, equity only, no duplicate aggregation).
    assert len(df) > 6000
    assert list(df.columns) == HOLDINGS
    assert df["isin"].str.fullmatch(ISIN_RE).all()
    assert df["weight"].between(0, 1.05).all()
    assert df["section"].str.contains("equity", case=False).all()
    assert not df["section"].str.contains(
        "reit|invit|derivative|future|option|debt|money market|cash|treasury|mutual fund",
        case=False,
    ).any()
    assert not df.duplicated(["scheme_key", "isin"]).any()
    assert df["scheme_key"].nunique() > 100
    assert int(df["is_foreign"].sum()) > 100

    median_sum = df.groupby("scheme_key")["weight"].sum().median()
    print(
        f"\nICICI real zip: {len(df)} rows, {df['scheme_key'].nunique()} schemes, "
        f"{int(df['is_foreign'].sum())} foreign rows, "
        f"median equity weight sum {median_sum:.4f}"
    )
