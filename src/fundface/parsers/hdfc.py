"""HDFC AMC disclosure parser.

HDFC publishes one XLSX per scheme (a single data sheet, e.g. ``HDFCEQ``).
The holdings table starts at a ``ISIN ... % to NAV`` header and is organised as a
sequence of top-level sections (equity / debt / money market / others) with
subsections beneath them.  Only the equity-like subsections are holdings; the
``Units issued by ReIT`` block sits *inside* the equity top-level section but
must be dropped (its rows carry ordinary 12-char INE ISINs).

Weights in the source are percentages of NAV (e.g. ``9.28``); the contract wants
a fraction (``0.0928``), so the scale is inferred with ``infer_weight_scale``.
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
    load_rows,
    norm_isin,
    sheet_names,
)

# Section labels live in the same column as the ISINs (col B / index 1).
TOP_EQUITY_RE = re.compile(r"equity\s*[&]\s*equity\s*related|equity\s+and\s+equity\s+related", re.I)
TOP_DEBT_RE = re.compile(r"^debt\s+instruments?$", re.I)
TOP_MM_RE = re.compile(r"^money\s+market\s+instruments?$", re.I)
TOP_OTHER_RE = re.compile(r"^others?$", re.I)
SUB_REIT_RE = re.compile(r"reit|invit", re.I)
TOTAL_RE = re.compile(r"^(sub\s*total|total|grand\s+total)$", re.I)
GRAND_TOTAL_RE = re.compile(r"^grand\s+total$", re.I)
STOP_RE = re.compile(
    r"portfolio\s+classification|^notes?:|nav\s+history|riskometer|"
    r"thinly\s+traded|non-traded|dividend\s+history|bonus\s+history",
    re.I,
)


def _cell(row: list[Any], idx: int) -> Any:
    try:
        return row[idx]
    except (IndexError, TypeError):
        return None


def _label(row: list[Any], idx: int) -> str:
    value = _cell(row, idx)
    return str(value).strip() if value is not None else ""


def _scheme_name(rows: list[list[Any]], fallback: str) -> str:
    """The scheme name is repeated in cell A1; use it when it looks plausible."""
    a1 = _label(rows[0], 0) if rows else ""
    if 8 < len(a1) < 220 and "mutual fund" not in a1.lower():
        return a1
    return fallback


def parse(path: str | Path) -> pd.DataFrame:
    """Parse one HDFC scheme XLSX into the exact contract ``holdings`` schema."""
    path = Path(path)
    sheets = sheet_names(path)
    sheet = next((s for s in sheets if s.strip().lower() != "index"), sheets[0])
    rows = load_rows(path, sheet)
    try:
        header_i, cols = find_header(rows)
    except ValueError as exc:
        raise ValueError(
            f"HDFC header row not found in {path.name} (sheet {sheet!r}): {exc}"
        ) from exc

    scheme = _scheme_name(rows, path.stem)
    isin_col = cols["isin"]
    qty_col = cols.get("quantity")
    value_col = cols.get("value")

    top = ""
    sub = ""
    records: list[dict[str, Any]] = []
    raw_weights: list[float] = []

    for i in range(header_i + 1, len(rows)):
        row = rows[i]
        label = _label(row, isin_col)

        # A security row is identified by a valid 12-char ISIN in the ISIN column.
        if ISIN.match(norm_isin(label)):
            top_is_equity = bool(top and TOP_EQUITY_RE.search(top))
            if not top_is_equity or SUB_REIT_RE.search(sub):
                continue  # REIT / debt / money-market / other subsections
            weight = as_float(_cell(row, cols["weight"]))
            if weight is None:
                continue
            section = " | ".join(part for part in (top, sub) if part)
            records.append(
                {
                    "scheme_key": scheme,
                    "scheme_name": scheme,
                    "isin": norm_isin(label),
                    "name": _label(row, cols["name"]),
                    "industry": _label(row, cols["industry"]),
                    "quantity": _cell(row, qty_col) if qty_col is not None else None,
                    "market_value_lakhs": _cell(row, value_col) if value_col is not None else None,
                    "weight": weight,  # percent for now; rescaled below
                    "section": section,
                    "source_sheet": sheet,
                    "source_row": i + 1,  # 1-based
                }
            )
            raw_weights.append(weight)
            continue

        # Non-security row: a section / subsection / total / trailing-table marker.
        if not label:
            continue
        if GRAND_TOTAL_RE.match(label) or STOP_RE.search(label):
            break  # end of the holdings table
        if TOP_EQUITY_RE.search(label):
            top, sub = label, ""
        elif TOP_DEBT_RE.match(label) or TOP_MM_RE.match(label) or TOP_OTHER_RE.match(label):
            top, sub = label, ""
        elif TOTAL_RE.match(label):
            pass  # Sub Total / Total do not change the active section
        else:
            sub = label  # e.g. "(a) Listed ...", "Equity", "(b) Units issued by ReIT"

    scale = infer_weight_scale(raw_weights)
    for record in records:
        record["weight"] = record["weight"] / scale

    return build_frame(records, amc="HDFC", source_file=path.name)


__all__ = ["parse"]
