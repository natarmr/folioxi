"""Polite downloader with a committed provenance manifest.

Rules: descriptive User-Agent, ~1 s between requests to the same host, skip
unchanged files, never store raw bytes in git (data/raw is gitignored).
"""

from __future__ import annotations

import csv
import hashlib
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import requests

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "MANIFEST.csv"
MANIFEST_FIELDS = [
    "source",
    "url",
    "fetched_at",
    "sha256",
    "size_bytes",
    "local_path",
    "notes",
]
# Some AMC CDNs 403 non-browser UAs, so keep a browser token but still identify
# the research client and a contact label in the string.
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) fundface-research/0.1"


def ist_now() -> str:
    """Timestamp in India Standard Time (UTC+05:30)."""
    from datetime import UTC, timedelta, timezone

    return datetime.now(timezone(timedelta(hours=5, minutes=30), name="IST")).strftime(
        "%Y-%m-%dT%H:%M:%S%z"
    )


class PoliteSession:
    def __init__(self, min_interval: float = 1.2) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self.min_interval = min_interval
        self._last: dict[str, float] = {}

    def get_bytes(self, url: str, timeout: int = 90) -> bytes:
        host = urlparse(url).netloc
        wait = self.min_interval - (time.monotonic() - self._last.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        r = self.session.get(url, timeout=timeout)
        self._last[host] = time.monotonic()
        r.raise_for_status()
        return r.content

    def download(
        self,
        url: str,
        dest_name: str,
        *,
        source: str,
        notes: str = "",
        force: bool = False,
    ) -> Path:
        """Download to data/raw/<dest_name>, cache on hash, append manifest row."""
        dest = RAW / dest_name
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = self.get_bytes(url)
        sha = hashlib.sha256(data).hexdigest()
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == sha:
            return dest  # unchanged: do not re-download / re-record
        if dest.exists() and not force:
            # Changed file: keep the old one, write alongside with a hash suffix.
            dest = RAW / f"{dest.stem}_{sha[:8]}{dest.suffix}"
        dest.write_bytes(data)
        with MANIFEST.open("a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
            w.writerow(
                {
                    "source": source,
                    "url": url,
                    "fetched_at": ist_now(),
                    "sha256": sha,
                    "size_bytes": len(data),
                    "local_path": str(dest.relative_to(ROOT)),
                    "notes": notes,
                }
            )
        return dest
