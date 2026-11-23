"""Shared building blocks for the per-AMC disclosure parsers.

Every parser exposes `parse(path) -> DataFrame` with the exact `holdings` schema from
the frozen contract. Parsers do not fetch, write or mutate anything. They may use
these helpers, but each AMC keeps its own rules for headers, sections and units.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any, Iterable

import openpyxl
import pandas as pd

# Parser frames are a superset of the frozen contract's `holdings` schema: they
# carry the official columns plus audit fields the pipeline needs for aliasing
# before a portfolio scheme_id is known. The curated Parquet dataset uses exactly
# the official columns; extra columns are permitted by contract v1's additive rule.
HOLDINGS = [
    "as_of_month", "scheme_id", "amc", "scheme_key", "scheme_name", "isin", "name",
    "industry", "quantity", "market_value_lakhs", "weight", "section", "is_foreign",
    "source_file", "source_sheet", "source_row",
    "month", "stock_isin", "raw_name", "canonical_name", "weight_pct", "instrument_type",
]
ISIN_RE = r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$"
ISIN = re.compile(ISIN_RE)
TOP_RE = re.compile(
    r"equity|debt|money market|cash|derivative|treasury|mutual fund|reit|invit|"
    r"^others$|other current|units issued|investment in",
    re.I,
)
SUB_RE = re.compile(
    r"listed|unlisted|sub total|^total$|futures|options|treasury bill|t-bill|repo|margin",
    re.I,
)
NON_SECURITY_RE = re.compile(
    r"total|subtotal|treasury|repo|triparty|net current|net receivable|net payable|"
    r"cash|margin|illiquid|portfolio turnover|ncd|certificate of deposit",
    re.I,
)
NON_EQUITY_RE = re.compile(r"reit|invit|derivative|future|option|debt|money market|cash|treasury|mutual fund", re.I)


# --------------------------------------------------------------------------- io
def _is_zip(path: Path) -> bool:
    with path.open("rb") as fh:
        return fh.read(2) == b"PK"


def sheet_names(path: Path) -> list[str]:
    """Sheet names for XLSX, XLSX-named-.xls and genuine BIFF .xls files."""
    if not _is_zip(path):
        import xlrd

        return xlrd.open_workbook(str(path)).sheet_names()
    with path.open("rb") as fh:
        book = openpyxl.load_workbook(fh, read_only=True, data_only=True)
        return list(book.sheetnames)


def load_rows(path: Path, sheet: str | int = 0) -> list[list[Any]]:
    """Return one sheet as a list of rows, with trailing empty cells stripped."""
    if not _is_zip(path):
        import xlrd

        ws = xlrd.open_workbook(str(path)).sheet_by_index(int(sheet))
        rows = [[c for c in ws.row_values(r)] for r in range(ws.nrows)]
    else:
        fh = path.open("rb")
        try:
            book = openpyxl.load_workbook(fh, read_only=True, data_only=True)
            ws = book[sheet] if isinstance(sheet, str) else book.worksheets[int(sheet)]
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
        finally:
            fh.close()
    return [_rstrip(r) for r in rows]


def load_zip_member(path: Path, member: str) -> list[list[Any]]:
    with zipfile.ZipFile(path) as z:
        data = z.read(member)
    book = openpyxl.load_workbook(__import__("io").BytesIO(data), read_only=True, data_only=True)
    rows = [list(r) for r in book.worksheets[0].iter_rows(values_only=True)]
    book.close()
    return [_rstrip(r) for r in rows]


def _rstrip(row: list[Any]) -> list[Any]:
    while row and (row[-1] is None or str(row[-1]).strip() == ""):
        row.pop()
    return row


# ---------------------------------------------------------------------- parsing
def as_float(value: Any) -> float | None:
    try:
        text = str(value).replace(",", "").replace("%", "").strip()
        return float(text) if text else None
    except (TypeError, ValueError):
        return None


def find_header(rows: list[list[Any]], scan: int = 15) -> tuple[int, dict[str, int]]:
    """Find the row with ISIN + weight columns and map semantic names to indices."""
    for i, row in enumerate(rows[:scan]):
        cells = [str(c or "").strip().lower() for c in row]
        if not any("isin" in c for c in cells):
            continue
        if not any("% to" in c or "% of nav" in c or "%holding" in c for c in cells):
            continue
        cols: dict[str, int] = {}
        for j, c in enumerate(cells):
            if "isin" in c:
                cols.setdefault("isin", j)
            if "% to" in c or "% of nav" in c or "%holding" in c:
                cols.setdefault("weight", j)
            if "name of" in c or "issuer" in c or "company" in c or "name" in c:
                cols.setdefault("name", j)
            if "industry" in c or "rating" in c:
                cols.setdefault("industry", j)
            if "quantity" in c:
                cols.setdefault("quantity", j)
            if ("market" in c and "value" in c) or "fair value" in c or "exposure" in c:
                cols.setdefault("value", j)
        if {"isin", "weight", "name"} <= cols.keys():
            return i, cols
    raise ValueError("header row not found")


def infer_weight_scale(weights: Iterable[float]) -> float:
    """Infer whether weights are fractions (0.05) or percent (5.0).

    The old max-of-holdings rule misread broad equal-weight index funds: every
    weight can be below 1.5 (e.g. 100 stocks at ~1% each) while still being a
    percentage. The total is a much stronger signal -- equity-like weights sum
    to roughly 1 as fractions or 100 as percent. Keep the max rule only as a
    fallback for partial lists that cannot be judged by their total (SBI's
    single-value GRAND TOTAL probe, for example, has a total of 100 or 1).
    """
    values = [float(v) for v in weights]
    if not values:
        return 1.0
    total = sum(values)
    if 50.0 <= total <= 150.0:
        return 100.0
    if 0.5 <= total <= 1.5:
        return 1.0
    return 100.0 if max(values) > 1.5 else 1.0


def is_equity(section: str) -> bool:
    return bool(re.search(r"equity", section, re.I)) and not NON_EQUITY_RE.search(section)


def norm_isin(value: Any) -> str:
    return str(value or "").strip().upper()


def clean_name(name: str) -> str:
    """Display-only canonical name (the pipeline replaces it with a global one)."""
    s = str(name or "").replace("\ufffd", "").strip()
    s = re.sub(r"\s+", " ", s)
    return re.sub(r"\s+([.,])", r"\1", s)


def build_frame(records: list[dict[str, Any]], *, amc: str, source_file: str) -> pd.DataFrame:
    """Turn parser records into the contract `holdings` columns plus audit fields.

    Records need: scheme_key, scheme_name, isin, name, weight, section, source_row.
    `scheme_id` and `month` are filled by the pipeline after alias resolution.
    Parser weights are fractions; `weight_pct` is the official percent field.
    """
    out: list[dict[str, Any]] = []
    for r in records:
        isin = norm_isin(r.get("isin"))
        raw = str(r.get("name") or "").strip()
        foreign = bool(isin) and not isin.startswith("INE")
        weight = float(r["weight"])
        row = {
            "as_of_month": "",
            "scheme_id": "",
            "amc": amc,
            "scheme_key": str(r.get("scheme_key") or "").strip(),
            "scheme_name": str(r.get("scheme_name") or "").strip(),
            "isin": isin,
            "name": raw,
            "industry": str(r.get("industry") or "").strip(),
            "quantity": as_float(r.get("quantity")),
            "market_value_lakhs": as_float(r.get("market_value_lakhs")),
            "weight": weight,
            "section": str(r.get("section") or "").strip(),
            "is_foreign": foreign,
            "source_file": str(source_file),
            "source_sheet": str(r.get("source_sheet") or ""),
            "source_row": int(r.get("source_row") or 0),
            # Official contract v1 columns:
            "month": "",
            "stock_isin": isin,
            "raw_name": raw,
            "canonical_name": clean_name(raw),
            "weight_pct": weight * 100.0,
            "instrument_type": "foreign" if foreign else "equity",
        }
        out.append(row)
    return pd.DataFrame(out, columns=HOLDINGS)


__all__ = [
    "ISIN", "TOP_RE", "SUB_RE", "NON_SECURITY_RE", "NON_EQUITY_RE", "sheet_names",
    "load_rows", "load_zip_member", "as_float", "find_header", "infer_weight_scale",
    "is_equity", "norm_isin", "build_frame",
]
