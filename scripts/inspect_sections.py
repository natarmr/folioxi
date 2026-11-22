"""Print section-marker rows and row/weight summaries for representative sheets."""

import re
import zipfile
from pathlib import Path

from fundface.eda.workbooks import load_sheet_rows

RAW = Path("data/raw")
SEC = re.compile(
    r"equity|debt|money market|cash|derivative|treasury|mutual fund|sub total|^total$|"
    r"fixed income|t-bill|treasury bill|reit|invit|other|futures|options|listed|unlisted|"
    r"investment in|portfolio",
    re.I,
)

# Extract one ICICI scheme for inspection
with zipfile.ZipFile(RAW / "ICICI_monthly_portfolio_2026-10.zip") as z:
    names = [n for n in z.namelist() if "flexi" in n.lower()]
    print("ICICI flexi files:", names)
    if names:
        z.extract(names[0], Path("data/interim/icici"))


def show(label, rows):
    print(f"\n########## {label}  total rows={len(rows)}")
    for i, r in enumerate(rows):
        cells = [str(c).strip() for c in r if c not in (None, "")]
        joined = " | ".join(cells)
        if not joined or len(cells) > 4:
            continue
        if SEC.search(joined):
            print(f"  {i+1:>4}: {joined[:150]}")
    print("  --- last 12 rows ---")
    for i, r in list(enumerate(rows))[-12:]:
        print(f"  {i+1:>4}: {[str(c)[:32] for c in r[:10]]}")


show("NIPPON GF", load_sheet_rows(RAW / "NIPPON_monthly_portfolio_2026-10.xls", "GF"))
show("PPFAS PPFCF", load_sheet_rows(RAW / "PPFAS_monthly_portfolio_2026-10.xls", "PPFCF"))
show("SBI SMEEF", load_sheet_rows(RAW / "SBI_monthly_portfolio_2026-10.xlsx", "SMEEF"))
show("HDFC FLEXI", load_sheet_rows(RAW / "HDFC_flexi_cap_fund_2026-10.xlsx", 0))
p = next(Path("data/interim/icici").rglob("*.xlsx"))
show("ICICI " + p.name, load_sheet_rows(p, 0))
