"""Fetch AMFI TER Excel and record provenance.

The amfipy client discovers months correctly but hardcodes a 60 s read timeout;
the full Excel is ~3 MB, so we use the same public endpoint via requests with a
longer timeout. Month discovery is still done with amfipy.

Usage: uv run python scripts/fetch_ter.py 10-2026
"""

import csv
import hashlib
import sys

import requests

from amfipy.ter import TERClient

from fundface.ingest.download import MANIFEST, MANIFEST_FIELDS, RAW, ist_now

DATA_URL = "https://www.amfiindia.com/api/populate-te-rdata-revised"
HEADERS = {
    "User-Agent": "fundface-research/0.1 (public-data feasibility; contact: engineer@fundface.local)",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.amfiindia.com/ter-of-mf-schemes",
}

if __name__ == "__main__":
    month = sys.argv[1]
    available = [m["MonthNumber"] for m in TERClient().months(year="2026-2027")]
    if month not in available:
        raise SystemExit(f"{month} not available; have {available}")
    r = requests.get(
        DATA_URL,
        params={"MF_ID": "All", "Month": month, "strCat": "-1", "strType": "-1", "excel": "true"},
        headers=HEADERS,
        timeout=300,
    )
    r.raise_for_status()
    data = r.content
    dest = RAW / f"AMFI_TER_{month}.xlsx"
    dest.write_bytes(data)
    with MANIFEST.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        w.writerow(
            {
                "source": "AMFI TER (public API; endpoint from amfipy)",
                "url": r.url,
                "fetched_at": ist_now(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "size_bytes": len(data),
                "local_path": str(dest.relative_to(MANIFEST.parent.parent)),
                "notes": "TER restructured 2026; base+brokerage+transaction+statutory",
            }
        )
    print(f"saved {dest} ({len(data)} bytes)")
