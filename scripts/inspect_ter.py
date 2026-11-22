from pathlib import Path

from fundface.eda.workbooks import load_sheet_rows, sheet_names

for month in ["10-2026", "11-2026"]:
    p = Path(f"data/raw/AMFI_TER_{month}.xlsx")
    names = sheet_names(p)
    print(f"\n### {p.name}: sheets={names}")
    for s in names[:2]:
        rows = load_sheet_rows(p, s, max_rows=12)
        print(f"--- {s}: sampled {len(rows)} rows")
        for i, r in enumerate(rows, 1):
            print(f"  {i:>2}: {[str(c)[:38] for c in r[:16]]}")
