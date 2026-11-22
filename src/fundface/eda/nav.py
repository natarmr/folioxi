"""Parse AMFI NAVAll.txt into a tidy scheme table and derive filter rules."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ISIN_RE = __import__("re").compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


def parse_navall(path: Path) -> pd.DataFrame:
    rows = []
    amc = ""
    category = ""
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("Scheme Code;"):
            continue
        if line.startswith("Open Ended Schemes(") or line.startswith("Closed Ended Schemes(") or line.startswith("Interval"):
            category = line
            continue
        parts = [p.strip() for p in line.split(";")]
        if len(parts) < 8:
            amc = line  # AMC name line
            continue
        if not parts[0].isdigit():
            continue
        code, isin_growth, isin_reinvest, name, plan, option, nav, date = parts[:8]
        rows.append(
            {
                "scheme_code": code,
                "isin_growth": isin_growth,
                "isin_reinvest": isin_reinvest,
                "scheme_name": name,
                "plan": plan,
                "option": option,
                "nav": pd.to_numeric(nav, errors="coerce"),
                "nav_date": date,
                "amc": amc,
                "category": category,
            }
        )
    return pd.DataFrame(rows)


def latest_per_scheme(df: pd.DataFrame) -> pd.DataFrame:
    """Keep one row per scheme code: the one with the most recent NAV date."""
    d = df.copy()
    d["dt"] = pd.to_datetime(d["nav_date"], format="%d-%b-%Y", errors="coerce")
    return d.sort_values("dt").drop_duplicates("scheme_code", keep="last").drop(columns="dt")


def equity_categories(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["category"].str.contains("Equity Scheme", case=False, na=False)]
