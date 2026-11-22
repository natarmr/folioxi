"""Join primitives: stock identity by ISIN vs name, and CAS scheme -> holdings name."""

from __future__ import annotations

import re
from collections import defaultdict
from difflib import SequenceMatcher

import pandas as pd

STOP = {
    "fund", "mutual", "scheme", "an", "open", "ended", "close", "closed", "the",
    "of", "ltd", "limited", "company", "co", "direct", "regular", "growth", "idcw",
    "option", "plan", "institutional", "payout", "reinvestment", "cum", "capital",
    "withdrawal", "income", "distribution", "a", "class",
}


def normalize_name(s: str) -> str:
    s = re.sub(r"\(.*?\)", " ", str(s).lower())
    toks = [t for t in re.findall(r"[a-z0-9]+", s) if t not in STOP]
    return " ".join(sorted(set(toks)))


def name_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize_name(a), normalize_name(b)).ratio()


def build_nav_isin_lookup(nav: pd.DataFrame) -> pd.DataFrame:
    """One row per scheme ISIN (growth or reinvestment) with its NAV metadata."""
    out = []
    for _, r in nav.iterrows():
        for col in ("isin_growth", "isin_reinvest"):
            isin = r[col]
            if isinstance(isin, str) and re.match(r"^INF[A-Z0-9]{9}$", isin.strip()):
                out.append(
                    {
                        "isin": isin.strip(),
                        "scheme_code": r["scheme_code"],
                        "scheme_name": r["scheme_name"],
                        "plan": r["plan"],
                        "option": r["option"],
                        "amc": r["amc"],
                        "category": r["category"],
                        "nav": r["nav"],
                        "nav_date": r["nav_date"],
                    }
                )
    return pd.DataFrame(out).drop_duplicates("isin", keep="first")


def best_name_match(query: str, candidates: list[str], cutoff: float = 0.84) -> tuple[str | None, float]:
    if not candidates:
        return None, 0.0
    nq = normalize_name(query)
    best, score = None, 0.0
    for c in candidates:
        s = SequenceMatcher(None, nq, normalize_name(c)).ratio()
        if s > score:
            best, score = c, s
    return (best, score) if score >= cutoff else (None, score)


def stock_identity_stats(holdings: pd.DataFrame) -> dict:
    """Quantify how much information is lost by joining stocks on name instead of ISIN."""
    pairs = holdings[["isin", "name"]].dropna().drop_duplicates()
    by_isin: dict[str, set[str]] = defaultdict(set)
    by_name: dict[str, set[str]] = defaultdict(set)
    for isin, name in pairs.itertuples(index=False):
        by_isin[isin].add(str(name).strip())
        by_name[str(name).strip()].add(isin)

    multi_name = {k: v for k, v in by_isin.items() if len(v) > 1}
    multi_isin = {k: v for k, v in by_name.items() if len(v) > 1}
    return {
        "distinct_isins": len(by_isin),
        "distinct_names": len(by_name),
        "isins_with_multiple_names": len(multi_name),
        "names_with_multiple_isins": len(multi_isin),
        "pct_isins_with_name_drift": round(100 * len(multi_name) / max(len(by_isin), 1), 2),
        "pct_names_ambiguous": round(100 * len(multi_isin) / max(len(by_name), 1), 2),
        "name_drift_examples": list(multi_name.items())[:8],
        "ambiguous_name_examples": list(multi_isin.items())[:8],
    }
