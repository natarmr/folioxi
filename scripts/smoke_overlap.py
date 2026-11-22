"""Feasibility smoke test: overlap of PPFAS Flexi Cap vs HDFC Flexi Cap."""

from pathlib import Path

import pandas as pd

from fundface.eda.overlap import pairwise_overlap

h = pd.read_csv(Path("data/interim/holdings_all.csv"), dtype={"isin": str})
h["weight"] = pd.to_numeric(h["weight"], errors="coerce")
h = h[h["weight"].notna()]

# Equity rows only; drop negative-weight derivative/section artefacts.
eq = h[h["section"].str.contains("equity", case=False, na=False)]
eq = eq[~eq["section"].str.contains("reit|derivative|future|option", case=False, na=False)]
eq = eq[eq["weight"] > 0]


def weights_for(scheme_id: str) -> tuple[dict[str, float], str]:
    sub = eq[eq["scheme_id"] == scheme_id]
    name = sub["scheme_name"].iloc[0] if len(sub) else f"NOT FOUND {scheme_id}"
    w = sub.groupby("isin")["weight"].sum().to_dict()
    return w, name


ppfas, pn = weights_for("PPFCF")
hdfc, hn = weights_for("HDFCEQ")
small, sn = weights_for("HDFCSMALLF")

print(f"PPFAS: {pn}: {len(ppfas)} stocks, weight sum={sum(ppfas.values()):.3f}")
print(f"HDFC : {hn}: {len(hdfc)} stocks, weight sum={sum(hdfc.values()):.3f}")
shared = sorted(set(ppfas) & set(hdfc))
print(f"shared ISINs: {len(shared)}")
print("overlap PPFAS vs HDFC Flexi:", round(pairwise_overlap(ppfas, hdfc), 4))
print("overlap HDFC Flexi vs HDFC Small:", round(pairwise_overlap(hdfc, small), 4))
print("top shared (min weight):")
for isin in sorted(shared, key=lambda x: -min(ppfas[x], hdfc[x]))[:10]:
    nm = eq[eq["isin"] == isin]["name"].iloc[0]
    print(f"  {isin} {nm[:42]:42} ppfas={ppfas[isin]:.4f} hdfc={hdfc[isin]:.4f} min={min(ppfas[isin],hdfc[isin]):.4f}")
