"""Disclosure link discovery and resumable, cached downloads.

URLs are always discovered from the AMC's own disclosure page (or a public index
linked from it), never built from a guessed template. Blocked hosts are reported as
manual steps; no protection is circumvented.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from fundface.pipeline.config import DISCLOSURE_PAGES, INTERIM, RAW
from fundface.pipeline.io import Fetcher

MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]


@dataclass
class Link:
    title: str
    url: str
    source_page: str

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


def clean_url(url: str) -> str:
    """Drop version/session query strings while keeping the path."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def _allowed_hosts(amc_key: str, page: str) -> set[str]:
    """Hosts we may download from: the configured disclosure page and HDFC's CDN."""
    hosts = {urlsplit(page).netloc.lower()}
    if amc_key == "HDFC":
        hosts.add("files.hdfcfund.com")
    return {h for h in hosts if h}


def _is_allowed_href(href: str, allowed: set[str]) -> bool:
    """Only absolute http(s) URLs on an allowlisted host are downloadable."""
    parts = urlsplit(href)
    return parts.scheme in {"http", "https"} and parts.netloc.lower() in allowed


def month_tokens(month: str) -> list[str]:
    y, m = month.split("-")
    name = MONTH_NAMES[int(m) - 1]
    return [name, name[:3], f"{name} {y}", f"{int(m)}/{y}", f"{m}/{y}",
            f"{name.replace(' ', '')}{y}", f"{y}-{m}"]


def _cache_path(amc_key: str, month: str) -> Path:
    d = INTERIM / "discovered"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{amc_key}_{month}.json"


def discover_links(amc_key: str, month: str, fetcher: Fetcher, *, refresh: bool = False) -> list[Link]:
    """Scrape the AMC disclosure page and return monthly portfolio file links."""
    cache = _cache_path(amc_key, month)
    page = DISCLOSURE_PAGES[amc_key]
    allowed = _allowed_hosts(amc_key, page)
    if cache.exists() and not refresh:
        cached = [Link(**x) for x in json.loads(cache.read_text(encoding="utf-8"))]
        # Re-validate cached URLs too: a stale/tampered cache must not bypass
        # the host allowlist that fresh discovery enforces.
        return [x for x in cached if _is_allowed_href(x.url, allowed)]
    try:
        response = fetcher.get(page)
    except Exception as exc:  # noqa: BLE001 - record and let caller continue
        raise RuntimeError(f"cannot open {amc_key} disclosure page: {exc}") from exc
    html = response.text
    links: list[Link] = []

    if amc_key == "HDFC":
        # The page embeds its file list as JSON; <a> tags alone do not expose it.
        pattern = re.compile(
            r'"title"\s*:\s*"([^"]+)"\s*,\s*"file"\s*:\s*\{[^}]*?"url"\s*:\s*"(https://files\.hdfcfund\.com/[^"]+)"',
            re.S,
        )
        for title, url in pattern.findall(html):
            title = unquote(title)
            url = clean_url(url.replace("\\/", "/"))
            if url.lower().endswith((".xlsx", ".xls")):
                links.append(Link(title=title, url=url, source_page=page))
    else:
        soup = BeautifulSoup(html, "lxml")
        for a in soup.find_all("a", href=True):
            href = clean_url(str(a["href"]))
            text = a.get_text(" ", strip=True)
            if not href.lower().endswith((".xls", ".xlsx", ".zip", ".pdf")):
                continue
            if href.startswith("/"):
                href = f"{urlsplit(page).scheme}://{urlsplit(page).netloc}{href}"
            if not _is_allowed_href(href, allowed):
                continue
            links.append(Link(title=text or Path(urlparse(href).path).name,
                              url=href, source_page=page))

    tokens = [t.lower() for t in month_tokens(month)]
    dated = [x for x in links if any(t in (x.title + " " + x.url).lower() for t in tokens)]
    # Some pages list files by URL folder (e.g. /2026/10/) rather than by title.
    if not dated:
        dated = [x for x in links if f"/{month.replace('-', '/')}/" in x.url.lower()]
    unique: dict[str, Link] = {}
    for link in dated:
        unique.setdefault(link.url, link)
    result = list(unique.values())
    cache.write_text(json.dumps([x.as_dict() for x in result], indent=2), encoding="utf-8")
    return result


def make_dest(amc_key: str, link: Link, month: str) -> str:
    """Stable local name: AMC + slugified scheme title + month."""
    title = re.sub(r"\.xlsx?$", "", link.title, flags=re.I)
    title = re.sub(r"(?i)(monthly\s+)?portfolio\s+disclosure", "", title)
    title = re.sub(r"(?i)\b(as on|as at|as-of)\b.*", "", title)
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:70] or "portfolio"
    return f"{amc_key}_{slug}_{month}.xlsx"


def download_links(
    amc_key: str,
    links: list[Link],
    fetcher: Fetcher,
    month: str,
    *,
    wanted: set[str] | None = None,
    limit: int | None = None,
    skip_existing: bool = True,
) -> tuple[list[Path], list[str], dict[str, Any]]:
    """Download links, resuming from existing cache. Returns (paths, manual, stats).

    Disclosure filenames carry the month, so an existing local file for this month
    is already the right version. `skip_existing` avoids hammering AMC CDNs with
    conditional revalidations on every rerun; clear data/raw to force a refresh.
    """
    paths: list[Path] = []
    manual: list[str] = []
    stats: dict[str, Any] = {"discovered": len(links), "downloaded": 0, "cached": 0, "failed": 0}
    n = 0
    for link in links:
        if wanted is not None and not any(w.lower() in link.title.lower().replace("_", " ") for w in wanted):
            continue
        if limit is not None and n >= limit:
            break
        n += 1
        dest_name = make_dest(amc_key, link, month)
        if skip_existing and (RAW / dest_name).exists():
            paths.append(RAW / dest_name)
            stats["cached"] += 1
            continue
        try:
            path, downloaded = fetcher.download(
                link.url, dest_name,
                source=f"{amc_key} AMC monthly disclosure",
                notes=f"{month} disclosure; URL discovered from {link.source_page}",
            )
        except Exception as exc:  # noqa: BLE001 - blocked site: report, do not evade
            stats["failed"] += 1
            manual.append(
                f"[{amc_key}] {link.title}: could not download ({type(exc).__name__}: {exc}). "
                f"Fetch manually from {link.url} and save as data/raw/{dest_name}"
            )
            continue
        paths.append(path)
        stats["downloaded" if downloaded else "cached"] += 1
    return paths, manual, stats


def existing_downloads(amc_key: str, month: str) -> list[Path]:
    """Files already in data/raw for an AMC (from an earlier, resumable run)."""
    return sorted(RAW.glob(f"{amc_key}_*_{month}.xls*")) + sorted(RAW.glob(f"{amc_key}_*_{month}.zip"))


def write_manual_steps(month_dir: Path, steps: list[str]) -> None:
    month_dir.mkdir(parents=True, exist_ok=True)
    (month_dir / "manual_steps.txt").write_text(
        "\n".join(steps) + ("\n" if steps else ""), encoding="utf-8"
    )


def summarize_fetch(stats: dict[str, Any], counter: dict[str, int]) -> dict[str, Any]:
    return {**stats, **counter, "at": datetime.now().isoformat(timespec="seconds")}
