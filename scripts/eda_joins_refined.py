"""AMC-aware CAS-scheme -> holdings join, separating coverage gaps from name drift."""

from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

from fundface.eda.joins import build_nav_isin_lookup, normalize_name
from fundface.eda.nav import equity_categories, latest_per_scheme, parse_navall

AMC_MAP = {
    "HDFC Mutual Fund": "HDFC",
    "Nippon India Mutual Fund": "NIPPON",
    "SBI Mutual Fund": "SBI",
    "ICICI Prudential Mutual Fund": "ICICI",
    "PPFAS Mutual Fund": "PPFAS",
}

nav = latest_per_scheme(parse_navall(Path("data/raw/NAVAll.txt")))
lookup = equity_categories(build_nav_isin_lookup(nav))
h = pd.read_csv("data/interim/holdings_all.csv")
by_amc = {a: sorted(g["scheme_name"].dropna().unique().tolist()) for a, g in h.groupby("amc")}

sample = lookup[lookup["amc"].isin(AMC_MAP)].drop_duplicates("scheme_name")
rows = []
for r in sample.itertuples(index=False):
    code = AMC_MAP[r.amc]
    cands = by_amc.get(code, [])
    q = normalize_name(r.scheme_name)
    best, score = None, 0.0
    for c in cands:
        s = SequenceMatcher(None, q, normalize_name(c)).ratio()
        if s > score:
            best, score = c, s
    status = "match" if score >= 0.84 else ("no_same_amc_scheme" if not cands else "name_drift")
    rows.append({"amc": code, "isin": r.isin, "nav_name": r.scheme_name, "best": best, "score": round(score, 3), "status": status})

df = pd.DataFrame(rows)
print("sample size:", len(df))
print(df["status"].value_counts().to_string())
print("\nmatch rate among schemes with a same-AMC holding present:")
covered = df[df["status"] != "no_same_amc_scheme"]
print(f"  covered={len(covered)} matched={(covered['status']=='match').sum()} rate={100*(covered['status']=='match').mean():.1f}%")
print("\nby AMC:")
print(pd.crosstab(df["amc"], df["status"]).to_string())
print("\nname-drift cases (same AMC, score < 0.84):")
print(df[df["status"] == "name_drift"][["amc", "nav_name", "best", "score"]].head(20).to_string(index=False))
df.to_csv("data/interim/join_refined.csv", index=False)
