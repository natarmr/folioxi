"""Check merged-cell usage in representative sheets."""

from pathlib import Path
import zipfile
import io

import openpyxl

RAW = Path("data/raw")
targets = [
    ("NIPPON", RAW / "NIPPON_monthly_portfolio_2026-10.xls", "GF"),
    ("PPFAS", RAW / "PPFAS_monthly_portfolio_2026-10.xls", "PPFCF"),
    ("SBI", RAW / "SBI_monthly_portfolio_2026-10.xlsx", "SMEEF"),
    ("HDFC", RAW / "HDFC_flexi_cap_fund_2026-10.xlsx", None),
]
for amc, p, sheet in targets:
    fh = p.open("rb")
    wb = openpyxl.load_workbook(fh, read_only=False, data_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    merged = [str(r) for r in ws.merged_cells.ranges]
    print(f"{amc}: sheet={ws.title} merged={len(merged)} examples={merged[:6]}")
    fh.close()

with zipfile.ZipFile(RAW / "ICICI_monthly_portfolio_2026-10.zip") as z:
    data = z.read("ICICI Prudential Flexi Cap Fund.xlsx")
wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
ws = wb.worksheets[0]
merged = [str(r) for r in ws.merged_cells.ranges]
print(f"ICICI: sheet={ws.title} merged={len(merged)} examples={merged[:6]}")
