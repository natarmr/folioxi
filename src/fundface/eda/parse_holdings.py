"""Parse AMC monthly disclosure workbooks into canonical holding rows.

Design goals: no hard-coded row numbers (except where a format truly needs them),
explicit section tracking so equity rows can be separated from debt/cash/derivatives,
and a single weight unit (fraction of NAV) across all AMCs.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from fundface.eda.workbooks import load_sheet_rows, sheet_names

ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
TOP_RE = re.compile(
    r"equity|debt|money market|cash|derivative|treasury|mutual fund|reit|invit|"
    r"^others$|other current|units issued|investment in",
    re.I,
)
SUB_RE = re.compile(r"listed|unlisted|sub total|^total$|futures|options|treasury bill|t-bill|repo|margin", re.I)
NON_SECURITY_RE = re.compile(
    r"total|subtotal|treasury|repo|triparty|net current|net receivable|net payable|"
    r"cash|margin|illiquid|portfolio turnover|ncd|certificate of deposit",
    re.I,
)
EQUITY_RE = re.compile(r"equity", re.I)
NON_EQUITY_RE = re.compile(r"reit|invit|derivative|future|option|debt|money market|cash|treasury|mutual fund", re.I)


@dataclass
class Holding:
    amc: str
    scheme_id: str
    scheme_name: str
    sheet: str
    isin: str
    name: str
    industry: str
    quantity: Any
    market_value_lakhs: Any
    weight: float
    section: str
    source_row: int


@dataclass
class SchemeFile:
    amc: str
    label: str
    path: Path
    sheet: str
    member: str | None = None


def find_header(rows: list[list[Any]], scan: int = 12) -> tuple[int, dict[str, int]]:
    """Locate the header row and map semantic column names to indices."""
    for i, row in enumerate(rows[:scan]):
        cells = [str(c or "").strip().lower() for c in row]
        if not any("isin" in c for c in cells):
            continue
        if not any("% to" in c or "% of nav" in c for c in cells):
            continue
        cols: dict[str, int] = {}
        for j, c in enumerate(cells):
            if "isin" in c:
                cols.setdefault("isin", j)
            if "% to" in c or "% of nav" in c:
                cols.setdefault("weight", j)
            if "name" in c or "issuer" in c or "company" in c:
                cols.setdefault("name", j)
            if "industry" in c or "rating" in c:
                cols.setdefault("industry", j)
            if "quantity" in c:
                cols.setdefault("quantity", j)
            if "market" in c and "value" in c or "fair value" in c or "exposure" in c:
                cols.setdefault("value", j)
        if {"isin", "weight", "name"} <= cols.keys():
            return i, cols
    raise ValueError("header row not found")


def _as_float(v: Any) -> float | None:
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _weight_scale(weights: list[float]) -> float:
    """Disclosures use either 0.05 or 5.0 for 5%; infer from the largest value."""
    if not weights:
        return 1.0
    return 100.0 if max(weights) > 1.5 else 1.0


def parse_rows(
    rows: list[list[Any]], amc: str, scheme_id: str, scheme_name: str, sheet: str
) -> tuple[list[Holding], dict[str, Any]]:
    header_i, cols = find_header(rows)
    top_section = ""
    section = ""
    raw: list[tuple[str, str, str, Any, Any, float, str, int]] = []
    named_weight_rows = 0
    security_rows = 0
    invalid_isin_examples: list[str] = []
    for i, row in enumerate(rows[header_i + 1 :], start=header_i + 2):
        def cell(key: str) -> Any:
            j = cols.get(key)
            return row[j] if j is not None and j < len(row) else None

        isin = str(cell("isin") or "").strip().upper()
        name = str(cell("name") or "").strip()
        weight = _as_float(cell("weight"))
        # Section markers: few populated cells, no ISIN, no numeric weight.
        populated = [str(c).strip() for c in row if c not in (None, "") and str(c).strip()]
        if not ISIN_RE.match(isin) and len(populated) <= 4:
            label = " ".join(populated)
            if TOP_RE.search(label):
                top_section = label[:120]
                section = top_section
                continue
            if SUB_RE.search(label):
                section = f"{top_section} | {label}"[:160]
                continue
        if weight is not None and name:
            named_weight_rows += 1
            if not NON_SECURITY_RE.search(name):
                security_rows += 1
            if not ISIN_RE.match(isin) and len(invalid_isin_examples) < 5:
                invalid_isin_examples.append(f"{isin!r} / {name[:40]}")
        if not ISIN_RE.match(isin) or weight is None:
            continue
        raw.append(
            (
                isin,
                name,
                str(cell("industry") or "").strip(),
                cell("quantity"),
                cell("value"),
                weight,
                section,
                i,
            )
        )
    scale = _weight_scale([r[5] for r in raw])
    holdings = [
        Holding(
            amc=amc,
            scheme_id=scheme_id,
            scheme_name=scheme_name,
            sheet=sheet,
            isin=r[0],
            name=r[1],
            industry=r[2],
            quantity=r[3],
            market_value_lakhs=r[4],
            weight=r[5] / scale,
            section=r[6],
            source_row=r[7],
        )
        for r in raw
    ]
    meta = {
        "header_row": header_i + 1,
        "columns": cols,
        "weight_scale": scale,
        "n_rows": len(rows),
        "n_holdings": len(holdings),
        "named_weight_rows": named_weight_rows,
        "security_rows": security_rows,
        "invalid_isin_examples": invalid_isin_examples,
    }
    return holdings, meta


def _scheme_name_from_rows(rows: list[list[Any]], fallback: str, amc: str = "") -> str:
    """Each AMC puts the scheme name in a different cell; use an explicit rule."""
    def at(r: int, c: int) -> str:
        try:
            return str(rows[r][c] or "").strip()
        except (IndexError, TypeError):
            return ""

    candidates = {
        "ICICI": [at(1, 1), at(2, 1)],
        "SBI": [at(2, 3), at(3, 1)],
        "NIPPON": [at(0, 1)],
        "PPFAS": [at(0, 1)],
        "HDFC": [at(0, 0)],
    }.get(amc, [])
    for s in candidates:
        if 8 < len(s) < 220 and "mutual fund" not in s.lower():
            return s
    for r in rows[:4]:
        for c in r:
            s = str(c or "").strip()
            if "fund" in s.lower() and 8 < len(s) < 220 and "mutual fund" not in s.lower():
                return s
    return fallback


def iter_scheme_files(amc: str, path: Path) -> Iterable[SchemeFile]:
    if amc == "ICICI":
        with zipfile.ZipFile(path) as z:
            for member in z.namelist():
                if member.lower().endswith((".xlsx", ".xls")):
                    yield SchemeFile(amc, Path(member).stem, path, "first", member)
        return
    for sheet in sheet_names(path):
        if sheet.lower() == "index":
            continue
        yield SchemeFile(amc, sheet, path, sheet)


def parse_scheme_file(sf: SchemeFile) -> tuple[list[Holding], dict[str, Any]]:
    if sf.member:
        with zipfile.ZipFile(sf.path) as z:
            import io

            import openpyxl

            data = z.read(sf.member)
            book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            ws = book.worksheets[0]
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        rows = load_sheet_rows(sf.path, sf.sheet)
    if not rows:
        return [], {"error": "empty sheet"}
    name = _scheme_name_from_rows(rows, sf.label, sf.amc)
    return parse_rows(rows, sf.amc, sf.label, name, sf.sheet)


def is_equity(h: Holding) -> bool:
    return bool(EQUITY_RE.search(h.section)) and not NON_EQUITY_RE.search(h.section)


def parse_all(amc: str, path: Path, *, limit: int | None = None) -> tuple[list[Holding], list[dict[str, Any]]]:
    holdings: list[Holding] = []
    metas: list[dict[str, Any]] = []
    for n, sf in enumerate(iter_scheme_files(amc, path)):
        if limit is not None and n >= limit:
            break
        try:
            hs, meta = parse_scheme_file(sf)
        except Exception as exc:  # keep going; report in meta
            metas.append({"scheme": sf.label, "error": str(exc)})
            continue
        meta["scheme"] = sf.label
        meta["scheme_name"] = hs[0].scheme_name if hs else sf.label
        holdings.extend(hs)
        metas.append(meta)
    return holdings, metas
