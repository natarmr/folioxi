"""PPFAS monthly-portfolio parser.

PPFAS publishes one BIFF ``.xls`` workbook with one sheet per scheme.  Every
sheet has the same layout: a scheme-name cell, a monthly-portfolio caption, a
holdings header, then top-level sections (``Equity & Equity related``,
``Equity & Equity related Foreign Investments``, ``Debt Instruments``,
``Money Market Instruments``, ``Derivatives``, ...) with subsections such as
``(a) Listed / awaiting listing on Stock Exchanges`` and ``(b) Reits``.

Only equity-like rows are emitted.  Foreign equity is a *separate top-level*
section and must be kept; REITs, preference shares, debt, money market,
treasury bills, mutual fund units and derivatives must not.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from fundface.parsers.base import (
    ISIN,
    as_float,
    build_frame,
    find_header,
    infer_weight_scale,
    is_equity,
    load_rows,
    sheet_names,
)

AMC = "PPFAS"

# PPFAS top-level section labels.  Deliberately narrower than base.TOP_RE:
# ``(b) Reits`` and ``Treasury Bill`` contain keywords matched by TOP_RE but
# are subsections here, and must stay attached to their equity/non-equity top.
TOP_SECTION_RE = re.compile(r"^(equity|debt|money market|derivatives?|others)\b", re.I)
TOTAL_LABEL_RE = re.compile(r"^(sub\s*total|total|grand total)\b", re.I)
# Debt-like instruments filed underneath ``Equity & Equity related``.
NON_EQUITY_SECTION_RE = re.compile(r"non.convertible|preference share|debenture", re.I)
NUMERIC_LABEL_RE = re.compile(r"^[-+]?[\d,]+(?:\.\d+)?%?$")


def _cell(row: list[Any], cols: dict[str, int], key: str) -> Any:
    j = cols.get(key)
    return row[j] if j is not None and j < len(row) else None


def _weight(value: Any) -> float | None:
    """Parse a disclosed weight; PPFAS uses ``$0.00%`` for tiny positions."""
    weight = as_float(value)
    if weight is None and "$" in str(value or ""):
        weight = 0.0
    return weight


def _scheme_name(rows: list[list[Any]], fallback: str) -> str:
    """The AMC-specific scheme-name cell is row 0, column 1 (0-based)."""
    try:
        name = str(rows[0][1] or "").strip()
    except (IndexError, TypeError):
        name = ""
    return name or fallback


def _section_label(row: list[Any], cols: dict[str, int]) -> str | None:
    """Return a section/subsection label for a text-only row, else None."""
    text = str(_cell(row, cols, "name") or "").strip()
    if not text or text.lower() in {"none", "nan"} or len(text) > 100:
        return None
    if NUMERIC_LABEL_RE.match(text):
        return None
    populated = [str(c).strip() for c in row if c not in (None, "") and str(c).strip()]
    if len(populated) > 6:  # ordinary data row / prose, not a section marker
        return None
    return text


def parse(path: str | Path) -> pd.DataFrame:
    """Return equity-like PPFAS holdings in the exact contract schema."""
    path = Path(path)
    records: list[dict[str, Any]] = []

    # Pass the sheet *index*: base.load_rows only accepts names for ZIP-based
    # workbooks and only indices for genuine BIFF .xls files.
    for index, sheet in enumerate(sheet_names(path)):
        rows = load_rows(path, index)
        if not rows:
            raise ValueError(f"sheet {sheet!r} has no header row")
        header_i, cols = find_header(rows)  # raises ValueError when absent
        scheme_name = _scheme_name(rows, sheet)

        top = ""
        section = ""
        sheet_records: list[dict[str, Any]] = []

        for source_row, row in enumerate(rows[header_i + 1:], start=header_i + 2):
            isin = str(_cell(row, cols, "isin") or "").strip().upper()
            name = str(_cell(row, cols, "name") or "").strip()
            weight = _weight(_cell(row, cols, "weight"))

            if not ISIN.fullmatch(isin):
                label = _section_label(row, cols)
                if label and not TOTAL_LABEL_RE.match(label):
                    if TOP_SECTION_RE.match(label):
                        top = label
                        section = label
                    else:
                        section = f"{top} | {label}" if top else label
                continue

            if weight is None or not name:
                continue
            if not is_equity(section) or NON_EQUITY_SECTION_RE.search(section):
                continue

            sheet_records.append({
                "scheme_key": sheet,
                "scheme_name": scheme_name,
                "isin": isin,
                "name": name,
                "industry": str(_cell(row, cols, "industry") or "").strip(),
                "quantity": _cell(row, cols, "quantity"),
                "market_value_lakhs": _cell(row, cols, "value"),
                "weight": float(weight),
                "section": section,
                "source_sheet": sheet,
                "source_row": source_row,
            })

        scale = infer_weight_scale(r["weight"] for r in sheet_records)
        for record in sheet_records:
            record["weight"] /= scale
        records.extend(sheet_records)

    return build_frame(records, amc=AMC, source_file=path.name)


__all__ = ["parse"]
