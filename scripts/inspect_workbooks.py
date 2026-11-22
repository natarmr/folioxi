"""Dump the shape and first rows of each downloaded disclosure workbook."""

from pathlib import Path

from fundface.eda.workbooks import load_sheet_rows, sheet_names

RAW = Path("data/raw")

TARGETS = [
    ("NIPPON", RAW / "NIPPON_monthly_portfolio_2026-10.xls", 2),
    ("PPFAS", RAW / "PPFAS_monthly_portfolio_2026-10.xls", 2),
    ("SBI", RAW / "SBI_monthly_portfolio_2026-10.xlsx", 2),
    ("HDFC_FLEXI", RAW / "HDFC_flexi_cap_fund_2026-10.xlsx", 2),
]

for name, path, nsheets in TARGETS:
    names = sheet_names(path)
    print(f"\n########## {name}: {len(names)} sheets -> {names[:12]}")
    for s in names[:nsheets]:
        rows = load_sheet_rows(path, s, max_rows=18)
        print(f"--- sheet {s!r}: {len(rows)} rows sampled")
        for i, r in enumerate(rows, 1):
            print(f"  {i:>2}: {[str(c)[:45] for c in r[:14]]}")
