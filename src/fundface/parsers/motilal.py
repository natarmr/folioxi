"""Motilal Oswal Mutual Fund monthly portfolio parser.

One workbook has an `Index` sheet plus one sheet per scheme. Each scheme sheet
repeats a BRSR-style header with ``ISIN`` and ``% to Net Assets`` (a fraction of
NAV). Only the ``Equity & Equity related`` top-level section is retained; debt,
money-market, TREPS, cash and notes are excluded. Scheme identity comes from the
sheet's own name cell so alias resolution can map it to the curated universe.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

from fundface.parsers.base import (
    ISIN,
    HOLDINGS,
    as_float,
    build_frame,
    find_header,
    infer_weight_scale,
    norm_isin,
)

TOP_EQUITY_RE = re.compile(r"equity\s*[&]\s*equity\s*related|equity\s+and\s+equity\s+related", re.I)
TOP_NONEQUITY_RE = re.compile(r"money\s+market|debt\s+instruments?|^others$|treasury|derivative", re.I)
STOP_RE = re.compile(r"^grand\s+total$|^not(e|es)\s*:|^\$\s*less than|total expense ratio", re.I)
TOTAL_RE = re.compile(r"^sub\s*total$|^total$", re.I)


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


_SKIP_NAME = re.compile(
    r"back to index|portfolio statement|registered office|investment manager|"
    r"asset management|\bcin\b|/appa|scheme code|monthly portfolio", re.I,
)


def _scheme_name(rows: list[tuple[Any, ...]], fallback: str) -> str:
    for row in rows[:12]:
        for value in row[:3]:
            text = _text(value)
            if 8 < len(text) < 140 and not _SKIP_NAME.search(text):
                return text
    return fallback


def parse(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    frames: list[pd.DataFrame] = []
    for sheet in book.sheetnames:
        if sheet.strip().lower() == "index":
            continue
        rows = list(book[sheet].iter_rows(values_only=True))
        try:
            header_i, cols = find_header(rows)
        except ValueError:
            # Debt/other scheme sheets may use a different layout; they are out
            # of v1 scope, so skip rather than fail the whole workbook.
            continue
        scheme = _scheme_name(rows, sheet)
        top = ""
        sub = ""
        records: list[dict[str, Any]] = []
        for offset, row in enumerate(rows[header_i + 1:], start=header_i + 2):
            isin_text = _text(row[cols["isin"]]) if cols["isin"] < len(row) else ""
            name_text = _text(row[cols["name"]]) if cols["name"] < len(row) else ""
            first_text = _text(row[0]) if row else ""
            label = name_text or first_text
            if STOP_RE.search(label):
                break
            if ISIN.fullmatch(norm_isin(isin_text)):
                if not TOP_EQUITY_RE.search(top):
                    continue
                weight = as_float(row[cols["weight"]]) if cols["weight"] < len(row) else None
                if weight is None:
                    continue
                records.append({
                    "scheme_key": scheme,
                    "scheme_name": scheme,
                    "isin": norm_isin(isin_text),
                    "name": name_text,
                    "industry": _text(row[cols["industry"]]) if cols["industry"] < len(row) else "",
                    "quantity": row[cols["quantity"]] if cols["quantity"] < len(row) else None,
                    "market_value_lakhs": row[cols["value"]] if cols["value"] < len(row) else None,
                    "weight": weight,
                    "section": " | ".join(part for part in (top, sub) if part),
                    "source_sheet": sheet,
                    "source_row": offset,
                })
                continue
            if TOTAL_RE.match(label):
                continue
            if TOP_EQUITY_RE.search(label):
                top, sub = label, ""
            elif TOP_NONEQUITY_RE.search(label):
                top, sub = label, ""
            elif label:
                sub = label

        if not records:
            continue
        scale = infer_weight_scale(r["weight"] for r in records)
        for record in records:
            record["weight"] = record["weight"] / scale
        frames.append(build_frame(records, amc="MOTILAL", source_file=path.name))
    book.close()
    if not frames:
        return pd.DataFrame(columns=HOLDINGS)
    return pd.concat(frames, ignore_index=True)[HOLDINGS]


__all__ = ["parse"]
