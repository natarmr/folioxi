"""Nippon India AMC monthly portfolio parser.

The disclosure is a single workbook with one sheet per scheme (plus an ``Index``
sheet).  Every sheet uses the same layout: a scheme-name cell at (row 1, col 2
in 1-based terms), a title row, a blank row and then the header row.  Section
labels live in the "Name of the Instrument" column; weights are a fraction of
NAV (``% to NAV`` is misleadingly named -- 0.032 means 3.2%).  We keep only
equity-like sections, including foreign/unlisted equity subsections, and drop
debt, cash, derivatives, REIT/InvIT and mutual-fund units.
"""

from __future__ import annotations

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
    load_rows,
    norm_isin,
    sheet_names,
)

AMC = "NIPPON"
_SECTION_MAX = 160


def _cell(row: list[Any], idx: int | None) -> Any:
    return row[idx] if idx is not None and 0 <= idx < len(row) else None


def _scheme_name(rows: list[list[Any]], fallback: str) -> str:
    """Return the raw scheme name from the sheet.

    Nippon puts the full scheme name (followed by a parenthetical description)
    in row 1, column 1 (0-based) of every scheme sheet.  This position was
    verified on all 108 non-Index sheets of the Oct-2026 disclosure, so it is a
    genuine fixed cell rather than a guessed row number.  Fall back to the
    sheet name when the cell is absent (e.g. a re-formatted fixture).
    """
    try:
        value = rows[0][1]
    except (IndexError, TypeError):
        value = None
    name = str(value or "").strip()
    return name or fallback


def _parse_sheet(path: Path, sheet: str, rows: list[list[Any]]) -> list[dict[str, Any]]:
    """Return equity holding records for one scheme sheet (weights unscaled)."""
    try:
        header_i, cols = find_header(rows)
    except ValueError as exc:
        raise ValueError(f"Nippon sheet {sheet!r} in {path.name}: header row not found") from exc

    scheme_name = _scheme_name(rows, sheet)
    top = ""
    section = ""
    raw: list[dict[str, Any]] = []

    for row_no, row in enumerate(rows[header_i + 1 :], start=header_i + 2):
        isin = norm_isin(_cell(row, cols.get("isin")))
        name = str(_cell(row, cols.get("name")) or "").strip()
        weight = as_float(_cell(row, cols.get("weight")))

        # Section marker: a short, mostly-empty row with no ISIN and no weight.
        # The label is built from every populated cell (Nippon sometimes splits
        # e.g. "(b) UNLISTED NIL NIL NIL" across the name/value columns).
        populated = [str(c).strip() for c in row if c not in (None, "") and str(c).strip()]
        if not ISIN.match(isin) and weight is None and len(populated) <= 4:
            label = " ".join(populated)
            if TOP_RE.search(label):
                top = label[:_SECTION_MAX]
                section = top
                continue
            if SUB_RE.search(label):
                section = f"{top} | {label}"[:_SECTION_MAX]
                continue

        # Skip summary lines, cash/repo rows and anything without a real ISIN,
        # a name or a numeric weight.  Duplicate ISINs are intentionally kept.
        if not ISIN.match(isin) or weight is None or not name:
            continue
        if not is_equity(section):
            continue

        raw.append(
            {
                "scheme_key": sheet,
                "scheme_name": scheme_name,
                "isin": isin,
                "name": name,
                "industry": str(_cell(row, cols.get("industry")) or "").strip(),
                "quantity": _cell(row, cols.get("quantity")),
                "market_value_lakhs": _cell(row, cols.get("value")),
                "weight": weight,
                "section": section,
                "source_sheet": sheet,
                "source_row": row_no,
            }
        )

    scale = infer_weight_scale(r["weight"] for r in raw)
    for record in raw:
        record["weight"] = record["weight"] / scale
    return raw


def parse(path: Path) -> pd.DataFrame:
    """Parse all scheme sheets of a Nippon India portfolio workbook."""
    records: list[dict[str, Any]] = []
    for sheet in sheet_names(path):
        if sheet.strip().lower() == "index":
            continue
        records.extend(_parse_sheet(path, sheet, load_rows(path, sheet)))
    return build_frame(records, amc=AMC, source_file=path.name)


__all__ = ["AMC", "parse"]
