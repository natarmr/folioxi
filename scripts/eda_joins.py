"""Cross-cutting joins: stock identity and CAS-scheme -> holdings-sheet mapping."""

import json
from pathlib import Path

import pandas as pd

from fundface.eda.joins import (
    best_name_match,
    build_nav_isin_lookup,
    stock_identity_stats,
)
from fundface.eda.nav import equity_categories, latest_per_scheme, parse_navall

INTERIM = Path("data/interim")
RAW = Path("data/raw")

nav = latest_per_scheme(parse_navall(RAW / "NAVAll.txt"))
lookup = build_nav_isin_lookup(nav)
nav_eq = equity_categories(lookup)
holdings = pd.read_csv(INTERIM / "holdings_all.csv", dtype=str)
holdings["weight"] = pd.to_numeric(holdings["weight"], errors="coerce")

print("NAVAll rows:", len(nav), "| distinct scheme ISINs:", len(lookup), "| equity ISINs:", len(nav_eq))
_dates = pd.to_datetime(nav["nav_date"], format="%d-%b-%Y", errors="coerce")
print("NAV date range:", _dates.min().date(), "->", _dates.max().date())

# ---- 1. Stock identity ----
stats = stock_identity_stats(holdings)
print("\n===== STOCK IDENTITY =====")
for k, v in stats.items():
    print(f"{k}: {v}")

# ---- 2. CAS scheme -> holdings sheet ----
holding_names = sorted(holdings["scheme_name"].dropna().unique().tolist())
# Sample CAS-style scheme ISINs from equity NAV rows, prefer major AMCs.
sample = nav_eq[nav_eq["amc"].str.contains("HDFC|Nippon|SBI|ICICI|PPFAS", case=False, na=False)]
sample = sample.drop_duplicates("scheme_name").head(250)
matched, failed = [], []
for row in sample.itertuples(index=False):
    best, score = best_name_match(row.scheme_name, holding_names)
    if best:
        matched.append((row.isin, row.scheme_name, best, round(score, 3), row.amc))
    else:
        failed.append((row.isin, row.scheme_name, round(score, 3), row.amc))

print("\n===== CAS-SCHEME -> HOLDINGS NAME JOIN =====")
print(f"tried={len(sample)} matched={len(matched)} failed={len(failed)} match_rate={100*len(matched)/max(len(sample),1):.1f}%")
print("sample matches:")
for m in matched[:12]:
    print("  ", m)
print("sample failures:")
for f in failed[:15]:
    print("  ", f)

# Plan/option collapse check: how many ISIN rows share a scheme_name within one AMC?
grp = nav_eq.groupby(["amc", "scheme_name"]).agg(
    isins=("isin", "nunique"), plans=("plan", "nunique"), options=("option", "nunique")
)
print("\nISINs per (AMC, scheme name) — plan/option collapse:")
print(grp["isins"].value_counts().head(8).to_dict())

(INTERIM / "join_matches.csv").write_text(
    pd.DataFrame(matched, columns=["isin", "nav_name", "holding_name", "score", "amc"]).to_csv(index=False)
)
(INTERIM / "join_failures.csv").write_text(
    pd.DataFrame(failed, columns=["isin", "nav_name", "best_score", "amc"]).to_csv(index=False)
)
(INTERIM / "stock_identity.json").write_text(json.dumps(stats, indent=2, default=str))
print("\nsaved join results to data/interim/")
