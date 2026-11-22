"""SBI Mutual Fund monthly portfolio parser.

The disclosure is one XLSX with an ``Index`` sheet plus one sheet per scheme.
Every sheet repeats the same BRSR-style header (``% to AUM`` at row 6 in the
source).  Weight units must still be decided per sheet: in this Oct-2026 file
all 119 sheets quote percent, but a max-of-holdings heuristic misreads low
weight sheets (e.g. ``SOF`` at 0.7) as fractions, so each sheet's own
``GRAND TOTAL (AUM)`` row is used as the unit probe.

Only equity-like rows are emitted: a top-level section must contain ``equity``
and must not look like a REIT / derivative / debt section.  Foreign equity is
kept and flagged by :func:`fundface.parsers.base.build_frame`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from fundface.parsers import base

AMC = "SBI"

# SBI prints section captions in the "Name of the Instrument" column, usually
# alone or together with a couple of NIL/placeholder cells.  Subsections such
# as "Foreign Securities and /or overseas ETF" need to be recognised as well
# so the `section` column can distinguish listed / foreign / unlisted equity.
_SUB_RE = re.compile(
    base.SUB_RE.pattern + r"|foreign|overseas|equity shares|real estate investment trust", re.I
)
_MAX_SECTION_CELLS = 5

# SBI lists REITs (and occasionally derivatives) *inside* the equity section,
# so the holding name itself must be screened as well as the section caption.
# Word boundaries avoid dropping legitimate names such as "Future Lifestyle".
_NON_EQUITY_NAME_RE = re.compile(
    r"\b(reit|invit|derivative|future|option)s?\b|real estate investment|\breal estate\b",
    re.I,
)


def _cell(row: list[Any], index: int | None) -> Any:
    if index is None or index >= len(row):
        return None
    return row[index]


def _scheme_name_from_rows(rows: list[list[Any]], fallback: str) -> str:
    """Read the ``SCHEME NAME :`` cell that SBI puts above the header."""
    for row in rows[:6]:
        for j, cell in enumerate(row):
            if "scheme name" in str(cell or "").lower():
                for nxt in range(j + 1, min(j + 4, len(row))):
                    value = str(row[nxt] or "").strip()
                    if value and "scheme name" not in value.lower():
                        return value
    # Older sheets occasionally omit the literal label.  Fall back to the
    # AMC-specific positions used by the EDA (0-based): (row 3, col 4) then
    # (row 4, col 2).
    for r, c in ((2, 3), (3, 1)):
        try:
            value = str(rows[r][c] or "").strip()
        except (IndexError, TypeError):
            continue
        if 8 < len(value) < 220 and "mutual fund" not in value.lower():
            return value
    return fallback


def _section(row: list[Any], isin: str) -> tuple[str, str] | None:
    """Return (kind, label) when the row is a section caption, else None."""
    if base.ISIN.match(isin):
        return None
    populated = [str(c).strip() for c in row if c not in (None, "") and str(c).strip()]
    if not populated or len(populated) > _MAX_SECTION_CELLS:
        return None
    label = " ".join(populated)
    if base.TOP_RE.search(label):
        return "top", label[:120]
    if _SUB_RE.search(label):
        return "sub", label[:160]
    return None


def _infer_scale(
    rows: list[list[Any]],
    cols: dict[str, int],
    header_i: int,
    raw: list[dict[str, Any]],
) -> float:
    """Infer this sheet's weight unit with :func:`base.infer_weight_scale`.

    Prefer the sheet's own ``GRAND TOTAL (AUM)`` row (100 = percent, 1 =
    fraction).  Max-of-holdings inference alone is unsafe for SBI: the equity
    weights of ``SRBF-CP`` top out at 1.26 and those of ``SOF`` at 0.7, both
    below the 1.5 threshold, although both sheets quote percent.
    """
    for row in rows[header_i + 1:]:
        name = str(_cell(row, cols.get("name")) or "").strip().lower()
        if "grand total" in name:
            probe = base.as_float(_cell(row, cols.get("weight")))
            if probe is not None:
                return base.infer_weight_scale([probe])
    return base.infer_weight_scale(record["weight"] for record in raw)


def _parse_sheet(rows: list[list[Any]], *, sheet: str, source_file: str) -> list[dict[str, Any]]:
    """Parse one sheet into raw records (weights still in source units)."""
    header_i, cols = base.find_header(rows)  # raises ValueError when absent
    scheme_name = _scheme_name_from_rows(rows, sheet)

    top = ""
    sub = ""
    raw: list[dict[str, Any]] = []

    for i, row in enumerate(rows[header_i + 1:], start=header_i + 2):
        isin = base.norm_isin(_cell(row, cols.get("isin")))
        marker = _section(row, isin)
        if marker is not None:
            kind, label = marker
            if kind == "top":
                top, sub = label, ""
            else:
                sub = label
            continue

        weight = base.as_float(_cell(row, cols.get("weight")))
        name = str(_cell(row, cols.get("name")) or "").strip()
        if not base.ISIN.match(isin) or weight is None or not name:
            continue
        if _NON_EQUITY_NAME_RE.search(name):
            continue

        section = top if not sub else f"{top} | {sub}"
        if not base.is_equity(section):
            continue

        raw.append({
            "scheme_key": sheet,
            "scheme_name": scheme_name,
            "isin": isin,
            "name": name,
            "industry": str(_cell(row, cols.get("industry")) or "").strip(),
            "quantity": _cell(row, cols.get("quantity")),
            "market_value_lakhs": _cell(row, cols.get("value")),
            "weight": weight,
            "section": section,
            "source_file": source_file,
            "source_sheet": sheet,
            "source_row": i,
        })

    if not raw:
        return raw

    # Per-sheet unit inference is critical: the unit is decided from each
    # sheet's own grand-total row, never from a workbook-wide constant.
    scale = _infer_scale(rows, cols, header_i, raw)
    for record in raw:
        record["weight"] = record["weight"] / scale
    return raw


def parse(path: str | Path) -> pd.DataFrame:
    """Parse every non-Index sheet of an SBI monthly portfolio workbook."""
    path = Path(path)
    source_file = path.name
    records: list[dict[str, Any]] = []
    for sheet in base.sheet_names(path):
        if sheet.strip().lower() == "index":
            continue
        records.extend(_parse_sheet(
            base.load_rows(path, sheet),
            sheet=sheet,
            source_file=source_file,
        ))
    return base.build_frame(records, amc=AMC, source_file=source_file)


__all__ = ["parse"]
