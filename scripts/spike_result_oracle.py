"""Dev-only: print a compact, PII-free Result summary from the Python oracle."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spike_extract_lines import _passwords  # noqa: E402

import casparser  # noqa: E402
from fundface.engine.analyze import analyze  # noqa: E402
from fundface.engine.ingest import portfolio_from_cas  # noqa: E402
from fundface.engine.reference import get_reference  # noqa: E402


def main() -> None:
    pdf = Path(sys.argv[1])
    as_of = date.fromisoformat(sys.argv[2] if len(sys.argv) > 2 else "2026-10-31")
    cas = None
    for password in _passwords():
        try:
            cas = casparser.read_cas_pdf(str(pdf), password)
            break
        except Exception:
            continue
    if cas is None:
        print(json.dumps({"error": "no configured password parsed that PDF"}))
        return

    reference = get_reference()
    portfolio = portfolio_from_cas(cas, reference, valuation_date=as_of)
    result = analyze(portfolio, reference)
    print(json.dumps({
        "raw_close": [float(s.close) for f in cas.folios for s in f.schemes],
        "txns": [
            [t.date.isoformat(), str(t.kind).split(".")[-1], float(t.amount), float(t.units)]
            for s in portfolio.schemes for t in s.transactions
        ],
        "portfolio": [
            {
                "scheme_id": s.scheme_id,
                "plan": s.plan,
                "units": s.closing_units,
                "nav": s.nav,
                "value": s.value,
                "n_txns": len(s.transactions),
                "net_invested": s.net_invested,
            }
            for s in portfolio.schemes
        ],
        "as_of": result.as_of,
        "source": result.source,
        "n_schemes": result.n_schemes,
        "stats": result.stats.model_dump(mode="json"),
        "overall": result.overall,
        "tier": result.tier,
        "archetype": result.archetype,
        "composition": result.composition,
        "xirr": result.analytics.xirr.model_dump(mode="json"),
        "excess_return": result.analytics.excess_return,
        "warnings_count": len(result.warnings),
        "data_needs_count": len(result.data_needs),
    }, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
