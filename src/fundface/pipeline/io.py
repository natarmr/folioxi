"""Raw-file cache and provenance manifest helpers (never commit raw bytes)."""

from __future__ import annotations

import csv
import hashlib
import json
import time
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

from fundface.pipeline.config import (
    BACKOFF_BASE,
    MANIFEST,
    MAX_RETRIES,
    MIN_REQUEST_INTERVAL,
    RAW,
    USER_AGENT,
)
from fundface.ingest.download import MANIFEST_FIELDS, ist_now


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest_digest(name: str) -> str | None:
    """Last recorded sha256 for data/raw/<name>, or None if never manifested."""
    if not MANIFEST.exists():
        return None
    digest: str | None = None
    with MANIFEST.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if Path(row.get("local_path", "")).name == name:
                digest = row.get("sha256") or None
    return digest


def verified_raw(name: str) -> bool:
    """A cached raw file is reusable only if its recorded hash still matches.

    Files with no manifest row (operator-supplied manual downloads) remain
    usable, preserving the documented manual-step workflow.
    """
    dest = RAW / name
    if not dest.is_file():
        return False
    expected = manifest_digest(name)
    return expected is None or sha256(dest.read_bytes()) == expected


def save_raw(name: str, data: bytes, *, source: str, url: str, notes: str = "") -> Path:
    """Write bytes under data/raw/<name>, cache on hash, append one manifest row."""
    RAW.mkdir(parents=True, exist_ok=True)
    dest = RAW / name
    digest = sha256(data)
    if dest.exists() and sha256(dest.read_bytes()) == digest:
        return dest
    dest.write_bytes(data)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        w.writerow({
            "source": source,
            "url": url,
            "fetched_at": ist_now(),
            "sha256": digest,
            "size_bytes": len(data),
            "local_path": str(dest.relative_to(MANIFEST.parent.parent)),
            "notes": notes,
        })
    return dest


class Fetcher:
    """Polite HTTP client: one request per host per interval, hash/ETag cache,
    retry with exponential backoff, resumable downloads keyed by a local name.
    """

    def __init__(self, *, min_interval: float = MIN_REQUEST_INTERVAL,
                 timeout: int = 90, max_retries: int = MAX_RETRIES) -> None:
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "application/json,text/html,application/xhtml+xml,*/*",
        })
        self.min_interval = min_interval
        self.timeout = timeout
        self.max_retries = max_retries
        self._last: dict[str, float] = {}
        self.counters = {"requests": 0, "cache_hits": 0, "not_modified": 0, "retries": 0}

    def get(self, url: str, *, extra_headers: dict[str, str] | None = None) -> requests.Response:
        host = urlparse(url).netloc
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last.get(host, 0.0))
            if wait > 0:
                time.sleep(wait)
            try:
                r = self.session.get(
                    url, timeout=self.timeout,
                    headers=extra_headers or {},
                    allow_redirects=True,
                )
                self._last[host] = time.monotonic()
                self.counters["requests"] += 1
                if r.status_code == 429 or r.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {r.status_code} from {url}", response=r)
                r.raise_for_status()
                return r
            except (requests.RequestException, OSError) as exc:
                self._last[host] = time.monotonic()
                last_error = exc
                if attempt < self.max_retries:
                    self.counters["retries"] += 1
                    time.sleep(BACKOFF_BASE ** attempt)
        assert last_error is not None
        raise last_error

    def download(self, url: str, dest_name: str, *, source: str,
                 notes: str = "", force: bool = False) -> tuple[Path, bool]:
        """Return (path, downloaded). Cached by sha256 and ETag/Last-Modified."""
        dest = RAW / dest_name
        headers: dict[str, str] = {}
        if dest.exists() and not force:
            etag_path = dest.with_suffix(dest.suffix + ".etag.json")
            if etag_path.exists():
                state = json.loads(etag_path.read_text(encoding="utf-8"))
                if state.get("url") == url:
                    for key in ("ETag", "Last-Modified"):
                        if state.get(key):
                            headers["If-None-Match" if key == "ETag" else "If-Modified-Since"] = state[key]
        r = self.get(url, extra_headers=headers)
        if r.status_code == 304:
            self.counters["not_modified"] += 1
            return dest, False
        data = r.content
        digest = sha256(data)
        if dest.exists() and sha256(dest.read_bytes()) == digest:
            self.counters["cache_hits"] += 1
            return dest, False
        path = save_raw(dest_name, data, source=source, url=url, notes=notes)
        state = {"url": url, "sha256": digest,
                 "ETag": r.headers.get("ETag", ""), "Last-Modified": r.headers.get("Last-Modified", "")}
        path.with_suffix(path.suffix + ".etag.json").write_text(
            json.dumps(state, indent=2), encoding="utf-8"
        )
        return path, True


def month_end(month: str) -> str:
    """Last calendar day of a YYYY-MM month."""
    d = datetime.strptime(month, "%Y-%m").replace(tzinfo=UTC)
    nxt = (d + timedelta(days=32)).replace(day=1)
    return (nxt - timedelta(days=1)).strftime("%Y-%m-%d")


def write_parquet(df: Any, path: Path) -> None:
    """Write one contract dataset as Parquet (frozen v1 storage format)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def write_csv(df: Any, path: Path) -> None:
    """Write a supplementary CSV (audit tables, not contract datasets)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")
