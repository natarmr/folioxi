"""Dev-only spike: compare PDF text extraction parity (no PII is printed).

Uses casparser's own PDFium-based extractor and reports aggregate metrics only.
The matching browser spike lives in web/scripts/spike-extract.mjs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _passwords() -> list[str]:
    values: list[str] = []
    for key, value in os.environ.items():
        if "PASSWORD" in key.upper() and value.strip():
            values.append(value.strip())
    env_file = ROOT / "cas_inbox" / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            if "PASSWORD" in key.upper() and value.strip():
                values.append(value.strip())
    return list(dict.fromkeys(values))


_DATE = re.compile(r"\d{1,2}[-/][A-Za-z]{3}[-/]\d{4}|\d{1,2}/\d{1,2}/\d{4}")
_ISIN = re.compile(r"\b(?:INF|INE)[A-Z0-9]{9}\b")
_AMOUNT = re.compile(r"\d[\d,]*\.\d{2}\b")


def _normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def metrics(lines: list[str]) -> dict[str, object]:
    hashes = sorted(hashlib.sha256(_normalise(line).encode()).hexdigest() for line in lines)
    fingerprint = hashlib.sha256("".join(hashes).encode()).hexdigest()[:12]
    return {
        "lines": len(lines),
        "lines_with_date": sum(bool(_DATE.search(line)) for line in lines),
        "lines_with_isin": sum(bool(_ISIN.search(line)) for line in lines),
        "lines_with_amount": sum(bool(_AMOUNT.search(line)) for line in lines),
        "median_line_chars": (
            statistics.median(len(line) for line in lines) if lines else 0
        ),
        "fingerprint": fingerprint,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    args = parser.parse_args()

    from casparser.parsers.extract import extract_pages

    pages = None
    for password in _passwords():
        try:
            pages = extract_pages(str(args.file), password)
            break
        except Exception:
            continue
    if pages is None:
        print(json.dumps({"error": "no configured password opened that PDF"}))
        return

    lines: list[str] = []
    chars = 0
    for page in pages:
        for line in page.lines:
            lines.append(line.text)
            chars += len(line.chars)

    result = metrics(lines)
    result["pages"] = len(pages)
    result["chars"] = chars
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
