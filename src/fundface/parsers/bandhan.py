"""Bandhan Mutual Fund monthly portfolio parser.

One XLSX per scheme. The header row contains ``Name of the Instrument``, ``ISIN``
and ``% to NAV``; weights are published as fractions (0.0262 = 2.62%). Top-level
sections live in the ISIN column: ``Equity & Equity related``, ``Debt Instruments``,
``Money Market Instruments`` and ``OTHERS``. Only equity-like subsections are
holdings; subtotals, the debt/cash blocks and the notes are excluded.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

from fundface.parsers.base import (
    ISIN,
    as_float,
    build_frame,
    find_header,
    infer_weight_scale,
    norm_isin,
)

TOP_EQUITY_RE = re.compile(r"equity\s*[&]\s*equity\s*related|equity\s+and\s+equity\s+related", re.I)
TOP_NONEQUITY_RE = re.compile(r"^debt\s+instruments?$|^money\s+market|^others$|treasury|derivative", re.I)
STOP_RE = re.compile(r"^grand\s+total$|^\$\s*less than|^notes?:|portfolio classification|riskometer", re.I)
TOTAL_RE = re.compile(r"^(sub\s*total|total)$", re.I)


def _cell(row: tuple[Any, ...], idx: int | None) -> Any:
    if idx is None or idx >= len(row):
        return None
    return row[idx]


def _label(row: tuple[Any, ...], idx: int | None) -> str:
    value = _cell(row, idx)
    return str(value).strip() if value is not None else ""


def _scheme_name(rows: list[tuple[Any, ...]], fallback: str) -> str:
    for row in rows[:5]:
        for value in row[:4]:
            text = str(value or "").strip()
            if 8 < len(text) < 120 and "portfolio statement" not in text.lower():
                return text
    return fallback


def parse(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheet_name = book.sheetnames[0]
    rows = list(book[sheet_name].iter_rows(values_only=True))
    book.close()

    try:
        header_i, cols = find_header(rows)
    except ValueError as exc:
        raise ValueError(f"Bandhan header row not found in {path.name}: {exc}") from exc

    scheme = _scheme_name(rows, path.stem)
    top = ""
    sub = ""
    records: list[dict[str, Any]] = []
    for offset, row in enumerate(rows[header_i + 1:], start=header_i + 2):
        isin_text = _label(row, cols.get("isin"))
        # Section labels live in the instrument-name column, not the ISIN column.
        label = _label(row, cols.get("name"))
        if not isin_text and not label:
            continue
        if STOP_RE.search(label):
            break
        if ISIN.fullmatch(norm_isin(isin_text)):
            if not TOP_EQUITY_RE.search(top):
                continue
            weight = as_float(_cell(row, cols.get("weight")))
            if weight is None:
                continue
            records.append({
                "scheme_key": scheme,
                "scheme_name": scheme,
                "isin": norm_isin(isin_text),
                "name": _label(row, cols.get("name")),
                "industry": _label(row, cols.get("industry")),
                "quantity": _cell(row, cols.get("quantity")),
                "market_value_lakhs": _cell(row, cols.get("value")),
                "weight": weight,
                "section": " | ".join(part for part in (top, sub) if part),
                "source_sheet": sheet_name,
                "source_row": offset,
            })
            continue
        if TOTAL_RE.match(label):
            continue
        if TOP_EQUITY_RE.search(label):
            top, sub = label, ""
        elif TOP_NONEQUITY_RE.search(label):
            top, sub = label, ""
        else:
            sub = label

    scale = infer_weight_scale(r["weight"] for r in records)
    for record in records:
        record["weight"] = record["weight"] / scale
    return build_frame(records, amc="BANDHAN", source_file=path.name)


__all__ = ["parse"]
