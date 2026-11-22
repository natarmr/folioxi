"""NAVAll quirks: staleness, zero NAV, blank plan/option, equity categories."""

from pathlib import Path

import pandas as pd

from fundface.eda.nav import parse_navall

df = parse_navall(Path("data/raw/NAVAll.txt"))
df["dt"] = pd.to_datetime(df["nav_date"], format="%d-%b-%Y", errors="coerce")
max_dt = df["dt"].max()
print("rows:", len(df), "schemes:", df["scheme_code"].nunique(), "AMCs:", df["amc"].nunique())
print("nav date range:", df["dt"].min().date(), "->", max_dt.date())
print("rows with NAV date == latest:", int((df["dt"] == max_dt).sum()))
print("stale rows (>7 days before latest):", int(((max_dt - df["dt"]).dt.days > 7).sum()))
print("zero/NaN NAV:", int((df["nav"].fillna(0) <= 0).sum()))
print("blank plan:", int(df["plan"].eq("").sum()), "blank option:", int(df["option"].eq("").sum()))
print("no growth ISIN:", int((~df["isin_growth"].str.startswith("INF")).sum()))
print("segregated/illiquid rows:", int(df["scheme_name"].str.contains("segregat|illiquid", case=False, na=False).sum()))
eq = df[df["category"].str.contains("Equity Scheme", case=False, na=False)]
print("equity-category rows:", len(eq), "equity schemes:", eq["scheme_code"].nunique())
print("\nequity category labels:")
for lab, n in eq["category"].value_counts().head(18).items():
    print(f"  {n:>5}  {lab}")
print("\nrows per AMC (equity, top 10):")
print(eq["amc"].value_counts().head(10).to_string())
