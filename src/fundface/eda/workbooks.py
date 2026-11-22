"""Helpers for opening the AMC disclosure workbooks.

Several AMCs ship a file with an .xls extension that is really XLSX (ZIP magic), and
openpyxl validates by filename extension. Opening the bytes as a file object avoids
that check; xlrd is used for genuine BIFF .xls files.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import openpyxl


def is_zip(path: Path) -> bool:
    return path.open("rb").read(2) == b"PK"


def load_sheet_rows(path: Path, sheet: str | int = 0, max_rows: int | None = None) -> list[list[Any]]:
    """Return rows of a sheet as lists of cell values, ignoring trailing empty columns."""
    if not is_zip(path):
        import xlrd

        book = xlrd.open_workbook(str(path))
        ws = book.sheet_by_index(0 if sheet == 0 else sheet)
        rows = [[ws.cell_value(r, c) for c in range(ws.ncols)] for r in range(ws.nrows)]
    else:
        # Keep the handle open until iter_rows is consumed (read-only mode streams).
        fh = path.open("rb")
        book = openpyxl.load_workbook(fh, read_only=True, data_only=True)
        ws = book[sheet] if isinstance(sheet, str) else book.worksheets[sheet]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        fh.close()
    if max_rows is not None:
        rows = rows[:max_rows]
    return [_rstrip(r) for r in rows]


def _rstrip(row: list[Any]) -> list[Any]:
    while row and (row[-1] is None or str(row[-1]).strip() == ""):
        row.pop()
    return row


def sheet_names(path: Path) -> list[str]:
    if not is_zip(path):
        import xlrd

        return xlrd.open_workbook(str(path)).sheet_names()
    with path.open("rb") as fh:
        book = openpyxl.load_workbook(fh, read_only=True, data_only=True)
        return list(book.sheetnames)
