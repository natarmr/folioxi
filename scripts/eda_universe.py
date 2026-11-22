"""Fund-universe feasibility: what NAVAll/TER can and cannot supply."""

from pathlib import Path

import pandas as pd

from fundface.eda.nav import parse_navall

nav = parse_navall(Path("data/raw/NAVAll.txt"))
eq = nav[nav["category"].str.contains("Equity Scheme", case=False, na=False)]
want = ["Large Cap", "Mid Cap", "Small Cap", "Flexi Cap", "Multi Cap", "ELSS", "Index"]
mask = eq["category"].apply(lambda s: any(w.lower() in s.lower() for w in want))
shortlisted = eq[mask]
print("equity-category schemes:", len(eq))
print("in v1 categories (large/mid/small/flexi/multi/ELSS/index):", len(shortlisted))
print("plans present:", sorted(shortlisted["plan"].unique())[:10])
print("options present:", sorted(shortlisted["option"].unique())[:12])
print("\nNAVAll columns:", nav.columns.tolist())
print("AUM column in NAVAll?", any("aum" in c.lower() for c in nav.columns))
ter = pd.read_excel("data/raw/AMFI_TER_10-2026.xlsx", nrows=1)
print("AUM column in TER?", any("aum" in c.lower() for c in ter.columns))
print("\nAMFI AUM api available in amfipy: /api/average-aum-fundwise (not fetched this run)")
print("\ntop-5 AMC equity scheme counts (NAVAll):")
for amc in ["Nippon India Mutual Fund", "HDFC Mutual Fund", "SBI Mutual Fund", "ICICI Prudential Mutual Fund", "PPFAS Mutual Fund"]:
    print(f"  {amc:34} {int((eq['amc']==amc).sum()):>4} equity / {int((nav['amc']==amc).sum()):>4} total")
