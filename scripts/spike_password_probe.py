"""Dev-only: report which configured password unlocks a PDF and how many text
lines casparser extracts. Prints no PDF text and no password values."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spike_extract_lines import _passwords


def main() -> None:
    from casparser.parsers.extract import extract_pages

    pdf = Path(sys.argv[1])
    for index, password in enumerate(_passwords()):
        try:
            pages = extract_pages(str(pdf), password)
        except Exception as exc:
            print(f"password[{index}]: failed ({type(exc).__name__})")
            continue
        lines = sum(len(page.lines) for page in pages)
        chars = sum(len(line.text) for page in pages for line in page.lines)
        print(f"password[{index}]: pages={len(pages)} lines={lines} chars={chars}")
        try:
            import casparser

            data = casparser.read_cas_pdf(str(pdf), password)
            schemes = sum(len(f.schemes) for f in data.folios)
            txns = sum(len(s.transactions) for f in data.folios for s in f.schemes)
            print(f"  read_cas_pdf: folios={len(data.folios)} schemes={schemes} txns={txns}")
        except Exception as exc:
            print(f"  read_cas_pdf: failed ({type(exc).__name__})")


if __name__ == "__main__":
    main()
