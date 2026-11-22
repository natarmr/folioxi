"""One canonical stock identity per ISIN, keeping every raw spelling."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import pandas as pd

# Supplementary audit tables (not part of the frozen v1 contract datasets).
STOCKS = ["isin", "canonical_name", "sector", "first_seen_month", "n_sources", "is_foreign"]
STOCK_NAMES = ["isin", "raw_name", "count", "first_seen_month"]


def canonicalize_stocks(holdings: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Return (stocks, stock_names, meta) from contract-schema holdings."""
    if holdings.empty:
        return (pd.DataFrame(columns=STOCKS), pd.DataFrame(columns=STOCK_NAMES),
                {"distinct_isins": 0, "multi_name_isins": 0})

    names: dict[str, Counter] = defaultdict(Counter)
    sectors: dict[str, Counter] = defaultdict(Counter)
    first: dict[str, str] = {}
    sources: dict[str, set[str]] = defaultdict(set)
    for row in holdings.itertuples(index=False):
        isin = str(row.stock_isin)
        name = str(row.raw_name or "").strip()
        if name:
            names[isin][name] += 1
        industry = str(row.industry or "").strip() if hasattr(row, "industry") else ""
        if industry:
            sectors[isin][industry] += 1
        month = str(row.month)
        first[isin] = min(first.get(isin, month), month) if first.get(isin) else month
        sources[isin].add(str(getattr(row, "source_file", "") or "curated"))

    stock_rows: list[dict[str, Any]] = []
    name_rows: list[dict[str, Any]] = []
    multi = 0
    for isin, counts in sorted(names.items()):
        # Most frequent spelling wins; prefer clean text over mojibake on a tie.
        canonical = sorted(
            counts.items(),
            key=lambda kv: (-kv[1], "\ufffd" in kv[0], kv[0]),
        )[0][0]
        if len(counts) > 1:
            multi += 1
        sector = ""
        if sectors[isin]:
            sector = sorted(sectors[isin].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        stock_rows.append({
            "isin": isin,
            "canonical_name": canonical,
            "sector": sector,
            "first_seen_month": first.get(isin, ""),
            "n_sources": len(sources[isin]),
            "is_foreign": not isin.startswith("INE"),
        })
        for raw, count in sorted(counts.items()):
            name_rows.append({
                "isin": isin,
                "raw_name": raw,
                "count": int(count),
                "first_seen_month": first.get(isin, ""),
            })

    stocks = pd.DataFrame(stock_rows, columns=STOCKS)
    stock_names = pd.DataFrame(name_rows, columns=STOCK_NAMES)
    meta = {
        "distinct_isins": len(stocks),
        "raw_spellings": len(stock_names),
        "multi_name_isins": multi,
        "pct_multi_name": round(100 * multi / max(len(stocks), 1), 1),
    }
    return stocks, stock_names, meta
