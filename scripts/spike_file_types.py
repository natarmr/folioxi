"""Dev-only: report detected CAS issuer/type for local test PDFs (no PII)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spike_extract_lines import _passwords  # noqa: E402

from casparser.parsers.detect import detect_cas_type, detect_file_type  # noqa: E402


def main() -> None:
    for arg in sys.argv[1:]:
        pdf = Path(arg)
        result = "no password worked"
        for password in _passwords():
            try:
                file_type = detect_file_type(str(pdf), password)
                cas_type = detect_cas_type(str(pdf), password)
                result = f"{file_type} / {cas_type}"
                break
            except Exception as exc:
                result = f"failed: {type(exc).__name__}"
        print(f"{pdf.name}: {result}")


if __name__ == "__main__":
    main()
