"""Fetch an arbitrary reference-data URL into data/raw/ with manifest entry.

Usage: uv run python scripts/fetch_url.py <url> <dest_name> <source> [notes]
"""

import sys

from fundface.ingest.download import PoliteSession

if __name__ == "__main__":
    url, dest, source = sys.argv[1:4]
    notes = sys.argv[4] if len(sys.argv) > 4 else ""
    p = PoliteSession().download(url, dest, source=source, notes=notes)
    print(f"saved {p} ({p.stat().st_size} bytes)")
