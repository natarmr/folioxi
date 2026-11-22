"""Per-AMC EDA: structure, sections, ISIN coverage, duplicates, weight sums."""

from pathlib import Path

import pandas as pd

from fundface.eda.parse_holdings import parse_all, is_equity

RAW = Path("data/raw")
SOURCES = {
    "NIPPON": RAW / "NIPPON_monthly_portfolio_2026-10.xls",
    "HDFC": None,  # five separate files below
    "SBI": RAW / "SBI_monthly_portfolio_2026-10.xlsx",
    "ICICI": RAW / "ICICI_monthly_portfolio_2026-10.zip",
    "PPFAS": RAW / "PPFAS_monthly_portfolio_2026-10.xls",
}
HDFC_FILES = sorted(RAW.glob("HDFC_*_2026-10.xlsx"))

all_holdings = []
rows = []
for amc, path in SOURCES.items():
    paths = HDFC_FILES if amc == "HDFC" else [path]
    hs, metas = [], []
    for p in paths:
        h, m = parse_all(amc, p)
        hs.extend(h)
        metas.extend(m)
    all_holdings.extend(hs)
    df = pd.DataFrame([h.__dict__ for h in hs])
    ok = [m for m in metas if "error" not in m]
    named = sum(m.get("security_rows", 0) for m in ok)
    invalid = sum(max(0, m.get("security_rows", 0) - m.get("n_holdings", 0)) for m in ok)
    eq = [h for h in hs if is_equity(h)]
    eqdf = pd.DataFrame([h.__dict__ for h in eq])
    by_scheme = df.groupby("scheme_id")["weight"].sum() if not df.empty else pd.Series(dtype=float)
    if not eqdf.empty:
        eq_by_scheme = eqdf.groupby("scheme_id")["weight"].sum()
    else:
        eq_by_scheme = pd.Series(dtype=float)
    rows.append(
        {
            "amc": amc,
            "schemes": len(metas),
            "parse_errors": sum("error" in m for m in metas),
            "header_rows": sorted({m.get("header_row") for m in ok}),
            "weight_scales": sorted({m.get("weight_scale") for m in ok}),
            "hld_rows": len(hs),
            "eq_rows": len(eq),
            "isin_cov_%": round(100 * len(hs) / named, 1) if named else None,
            "bad_isin_rows": invalid,
            "dup_isins": int(df.duplicated(["scheme_id", "isin"]).sum()) if not df.empty else 0,
            "eq_dup_isins": int(eqdf.duplicated(["scheme_id", "isin"]).sum()) if not eqdf.empty else 0,
            "null_names": int(df["name"].eq("").sum()) if not df.empty else 0,
            "null_industry": int(df["industry"].eq("").sum()) if not df.empty else 0,
            "wsum_min": round(by_scheme.min(), 3) if len(by_scheme) else None,
            "wsum_med": round(by_scheme.median(), 3) if len(by_scheme) else None,
            "wsum_max": round(by_scheme.max(), 3) if len(by_scheme) else None,
            "eq_wsum_med": round(eq_by_scheme.median(), 3) if len(eq_by_scheme) else None,
        }
    )
    print(f"\n===== {amc}: {len(metas)} schemes, {len(hs)} holding rows, {len(eq)} equity rows")
    for m in metas[:2]:
        print("  meta:", {k: m[k] for k in ("scheme", "header_row", "weight_scale", "n_holdings", "named_weight_rows") if k in m})
    if invalid:
        bad = [e for m in ok for e in m.get("invalid_isin_examples", [])][:5]
        print("  invalid ISIN examples:", bad)
    print("  weight sums (all):", by_scheme.describe().to_dict() if len(by_scheme) else {})

out = pd.DataFrame(rows)
out.to_csv("data/interim/quality_by_amc.csv", index=False)
print("\n\n===== SUMMARY =====")
print(out.to_string(index=False))

hd = pd.DataFrame([h.__dict__ for h in all_holdings])
hd.to_csv("data/interim/holdings_all.csv", index=False)
print("\nsaved data/interim/holdings_all.csv", len(hd), "rows")
