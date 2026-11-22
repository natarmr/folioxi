"""Fetch a handful of HDFC equity monthly portfolio files (one file per scheme).

URLs were scraped from https://www.hdfcfund.com/statutory-disclosure/portfolio/monthly-portfolio
in Nov 2026. We drop the ?VersionId= query suffix: the clean S3 path works and avoids
query-string URLs. HDFC's robots.txt returns 403, so nothing can be read from it.
"""

from urllib.parse import quote

from fundface.ingest.download import PoliteSession

SCHEMES = [
    "Flexi Cap Fund",
    "Large Cap Fund",
    "Mid Cap Fund",
    "Small Cap Fund",
    "Multi Cap Fund",
]
BASE = "https://files.hdfcfund.com/s3fs-public/2026-11/"


def url_for(scheme: str) -> str:
    fname = f"Monthly HDFC {scheme} - 31 October 2026.xlsx"
    return BASE + quote(fname)


if __name__ == "__main__":
    s = PoliteSession()
    for scheme in SCHEMES:
        dest = f"HDFC_{scheme.lower().replace(' ', '_')}_2026-10.xlsx"
        p = s.download(
            url_for(scheme),
            dest,
            source="HDFC AMC",
            notes="Oct 2026 monthly portfolio, one file per scheme; clean URL",
        )
        print(f"{scheme}: {p.stat().st_size} bytes")
