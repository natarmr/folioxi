"""Fetch AMFI NAVAll.txt into data/raw/ and record it in the manifest."""

from fundface.ingest.download import PoliteSession

URL = "https://portal.amfiindia.com/spages/NAVAll.txt"

if __name__ == "__main__":
    s = PoliteSession()
    p = s.download(
        URL,
        "NAVAll.txt",
        source="AMFI NAVAll",
        notes="daily NAV file; latest NAV dates observed 18-22 Nov 2026",
    )
    print(f"saved {p} ({p.stat().st_size} bytes)")
