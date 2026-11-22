"""TER EDA: 2026 restructured columns, coverage, and fee-drag input choice."""

from pathlib import Path

import pandas as pd

RAW = Path("data/raw")


def col(df: pd.DataFrame, *needles: str) -> str:
    for c in df.columns:
        if all(n.lower() in c.lower() for n in needles):
            return c
    raise KeyError(needles)


for month in ["10-2026", "11-2026"]:
    df = pd.read_excel(RAW / f"AMFI_TER_{month}.xlsx", sheet_name="TER_Revised")
    df.columns = [str(c).strip() for c in df.columns]
    print(f"\n===== TER {month}: {len(df)} rows, {df['NSDL Scheme Code'].nunique()} schemes")
    print("columns:", df.columns.tolist())
    df["dt"] = pd.to_datetime(df["TER Date"], errors="coerce")
    print("date range:", df["dt"].min().date(), "->", df["dt"].max().date())
    latest = df.sort_values("dt").drop_duplicates("NSDL Scheme Code", keep="last")
    eq = latest[latest["Scheme Category"].str.contains("Equity", case=False, na=False)]
    print(f"equity schemes (latest row each): {len(eq)}")
    reg_total = col(df, "Regular Plan", "Total TER")
    drt_total = col(df, "Direct Plan", "Total TER")
    for label, c in [
        ("reg BER", col(df, "Regular Plan", "Base Expense")),
        ("reg brokerage", col(df, "Regular Plan", "Brokerage")),
        ("reg transaction", col(df, "Regular Plan", "Transaction Cost")),
        ("reg statutory", col(df, "Regular Plan", "Statutory")),
        ("reg TOTAL", reg_total),
        ("dir BER", col(df, "Direct Plan", "Base Expense")),
        ("dir TOTAL", drt_total),
    ]:
        s = pd.to_numeric(eq[c], errors="coerce")
        print(f"  {label:16}: median={s.median():.2f} mean={s.mean():.2f} n={s.notna().sum()}")
    delta = pd.to_numeric(eq[reg_total], errors="coerce") - pd.to_numeric(eq[drt_total], errors="coerce")
    print(f"  regular-minus-direct median={delta.median():.2f} pp")
    comps = [
        col(df, "Regular Plan", "Base Expense"),
        col(df, "Regular Plan", "Brokerage"),
        col(df, "Regular Plan", "Transaction Cost"),
        col(df, "Regular Plan", "Statutory"),
    ]
    s = eq[comps].apply(pd.to_numeric, errors="coerce").sum(axis=1)
    total = pd.to_numeric(eq[reg_total], errors="coerce")
    print(f"  sum(components) vs total: median abs diff={(s-total).abs().median():.4f} pp")
