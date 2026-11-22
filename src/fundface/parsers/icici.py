"""ICICI Prudential AMC monthly-portfolio parser.

The disclosure is a zip with one XLSX workbook per scheme (the Oct-2026 file has
151 members).  The first worksheet of each workbook holds the portfolio table;
45 of the workbooks also contain a second sheet named ``Derivative`` which is
deliberately never read, because the frozen contract only admits equity-like
holdings.  Section labels live in the name column and are tracked while walking
the rows below the header, so debt / money-market / REIT / futures blocks can be
dropped without hard-coding row numbers.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

from fundface.parsers.base import (
    ISIN,
    SUB_RE,
    TOP_RE,
    as_float,
    build_frame,
    find_header,
    infer_weight_scale,
    is_equity,
    load_zip_member,
)

AMC = "ICICI"
WORKBOOK_SUFFIXES = (".xlsx", ".xlsm", ".xls")
# load_zip_member always reads book.worksheets[0].
SHEET_LABEL = "first"


def _scheme_name(rows: list[list[Any]], fallback: str) -> str:
    """ICICI puts the portfolio name in column B of the second row.

    The third row is ``Portfolio as on <date>``; the generic EDA helper would
    accept it as a name when row 2 is blank, so guard against it here.
    """

    def at(r: int, c: int) -> str:
        try:
            return str(rows[r][c] or "").strip()
        except (IndexError, TypeError):
            return ""

    for r in (1, 2):
        value = at(r, 1)
        if (
            8 < len(value) < 220
            and "mutual fund" not in value.lower()
            and "portfolio as on" not in value.lower()
        ):
            return value
    return fallback


def _cell(row: list[Any], cols: dict[str, int], key: str) -> Any:
    j = cols.get(key)
    return row[j] if j is not None and 0 <= j < len(row) else None


def _member_rows(
    rows: list[list[Any]], *, scheme_key: str, scheme_name: str
) -> list[dict[str, Any]]:
    """Extract equity-like holding records from one scheme workbook's rows."""
    header_i, cols = find_header(rows)
    top = ""
    section = ""
    raw: list[tuple[str, str, str, Any, Any, float, str, int]] = []

    for i, row in enumerate(rows[header_i + 1 :], start=header_i + 2):
        isin = str(_cell(row, cols, "isin") or "").strip().upper()
        name = str(_cell(row, cols, "name") or "").strip()
        weight = as_float(_cell(row, cols, "weight"))

        # Section labels are short rows in the name column with no valid ISIN.
        # Some carry their own subtotal value/weight in the same row (<= 4 cells).
        populated = [str(c).strip() for c in row if c not in (None, "") and str(c).strip()]
        if not ISIN.match(isin) and len(populated) <= 4:
            label = " ".join(populated)
            if TOP_RE.search(label):
                top = label[:120]
                section = top
                continue
            if SUB_RE.search(label):
                section = f"{top} | {label}"[:160]
                continue

        if not ISIN.match(isin) or weight is None or not name:
            continue
        raw.append(
            (
                isin,
                name,
                str(_cell(row, cols, "industry") or "").strip(),
                _cell(row, cols, "quantity"),
                _cell(row, cols, "value"),
                weight,
                section,
                i,
            )
        )

    equity = [r for r in raw if is_equity(r[6])]
    if not equity:
        return []
    # ICICI discloses fractions of NAV; inferWeightScale still copes with a
    # percent-style disclosure without touching the other AMCs' rules.
    scale = infer_weight_scale(r[5] for r in equity)

    return [
        {
            "scheme_key": scheme_key,
            "scheme_name": scheme_name,
            "isin": isin,
            "name": name,
            "industry": industry,
            "quantity": quantity,
            "market_value_lakhs": value,
            "weight": weight / scale,
            "section": sec,
            "source_sheet": SHEET_LABEL,
            "source_row": row_no,
        }
        for isin, name, industry, quantity, value, weight, sec, row_no in equity
    ]


def parse(path: Path) -> pd.DataFrame:
    """Return the union of equity-like holdings from every workbook in *path*."""
    path = Path(path)
    records: list[dict[str, Any]] = []

    with zipfile.ZipFile(path) as archive:
        members = [
            m
            for m in archive.namelist()
            if not m.endswith("/") and m.lower().endswith(WORKBOOK_SUFFIXES)
        ]

    for member in members:
        rows = load_zip_member(path, member)
        if not rows:
            raise ValueError(f"{member}: empty workbook, header row not found")
        scheme_key = Path(member).stem
        try:
            records.extend(
                _member_rows(
                    rows,
                    scheme_key=scheme_key,
                    scheme_name=_scheme_name(rows, scheme_key),
                )
            )
        except ValueError as exc:
            # A malformed member is a hard error, never a silent skip.
            raise ValueError(f"{member}: {exc}") from exc

    return build_frame(records, amc=AMC, source_file=path.name)


__all__ = ["parse"]
