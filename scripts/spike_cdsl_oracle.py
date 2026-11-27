"""Dev-only: aggregate-only CDSL Result summary from the Python oracle.
Never prints investor, PAN, folio or raw CAS text."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spike_extract_lines import _passwords  # noqa: E402

import casparser  # noqa: E402
from fundface.engine.analyze import analyze  # noqa: E402
from fundface.engine.ingest import portfolio_from_cdsl_cas  # noqa: E402
from fundface.engine.reference import get_reference  # noqa: E402


def main() -> None:
    pdf = Path(sys.argv[1])
    as_of = date.fromisoformat(sys.argv[2] if len(sys.argv) > 2 else "2026-10-31")
    cas = None
    for password in _passwords():
        try:
            parsed = casparser.read_cas_pdf(str(pdf), password)
            if str(getattr(parsed, "file_type", "")).upper().endswith("CDSL"):
                cas = parsed
                break
        except Exception:
            continue
    if cas is None:
        print(json.dumps({"error": "no configured password parsed a CDSL statement"}))
        return

    reference = get_reference()
    portfolio = portfolio_from_cdsl_cas(cas, reference, valuation_date=as_of)
    result = analyze(portfolio, reference)
    print(json.dumps({
        "funds": [
            {"scheme_id": s.scheme_id, "units": s.closing_units, "value": s.value}
            for s in portfolio.schemes
        ],
        "stats": result.stats.model_dump(mode="json"),
        "overall": result.overall,
        "tier": result.tier,
        "archetype": result.archetype,
        "warnings_count": len(result.warnings),
    }, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
