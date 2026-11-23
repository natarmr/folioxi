"""Run the engine on YOUR OWN CAS, locally, printing only to the terminal.

    py -3.12 scripts/run_local_cas.py path/to/cas.pdf
    # password can come from cas_inbox/.env (CAS_PASSWORD=...) or the environment
    py -3.12 scripts/run_local_cas.py --manual      # demo with a synthetic portfolio

Privacy rules enforced here:
  * casparser is called with its DEFAULT backend and no optional mupdf extra.
  * parsing happens in memory; this script opens no output file and writes no logs.
  * error paths print generic messages, never CAS contents or parser internals.
  * the result is scanned for PAN/contact/folio patterns before it is printed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fundface.engine import (  # noqa: E402
    analyze,
    find_pii,
    get_reference,
    portfolio_from_cas,
)
from fundface.engine.models import ManualEntry  # noqa: E402
from fundface.engine.ingest import portfolio_from_manual  # noqa: E402


def _demo(reference):
    """A fully synthetic demo so the script can be run without a real CAS."""
    entry = ManualEntry(
        scheme_name="Parag Parikh Flexi Cap Fund",
        isin="INF879O01027",
        plan="Direct",
        units=2000.0 / 90.0,  # two 1,000 rupee buys at a price of 90
        nav=100.0,
        purchases=[
            {"date": date(2026, 8, 15), "amount": 1000.0, "price": 90.0, "kind": "sip"},
            {"date": date(2026, 9, 15), "amount": 1000.0, "price": 90.0, "kind": "sip"},
        ],
    )
    return portfolio_from_manual([entry], reference, valuation_date=date(2026, 10, 31))


def _load_env_file(path: Path) -> None:
    """Read CAS_PASSWORD from a local env file if the environment has none.

    The value is never echoed, logged or written anywhere. An existing
    environment variable always wins, so the file is only a convenience.
    """
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        if key.strip() == "CAS_PASSWORD" and value.strip() and not os.environ.get("CAS_PASSWORD"):
            os.environ["CAS_PASSWORD"] = value.strip().strip('"').strip("'")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cas_pdf", nargs="?", help="path to your own CAMS/KFintech CAS PDF")
    parser.add_argument("--manual", action="store_true", help="run the synthetic demo instead")
    parser.add_argument("--as-of", help="valuation date YYYY-MM-DD (default: today)")
    parser.add_argument("--env-file", default=str(ROOT / "cas_inbox" / ".env"),
                        help="local KEY=VALUE file (default: cas_inbox/.env)")
    args = parser.parse_args()
    _load_env_file(Path(args.env_file))

    reference = get_reference()
    valuation = date.fromisoformat(args.as_of) if args.as_of else date.today()

    if args.manual or not args.cas_pdf:
        portfolio = _demo(reference)
    else:
        try:
            import casparser  # default backend; no extras installed
        except ImportError:
            print("casparser is not installed. Run: pip install casparser (no mupdf extra).")
            return 2
        password = os.environ.get("CAS_PASSWORD", "")
        try:
            # No `backend=` argument: casparser's default backend is used.
            cas_data = casparser.read_cas_pdf(str(Path(args.cas_pdf)), password)
        except Exception:
            # Deliberately generic: parser exceptions can echo document content.
            print("Could not parse that CAS. Check the file and password.")
            return 2
        try:
            portfolio = portfolio_from_cas(cas_data, reference, valuation_date=valuation)
        except Exception:
            print("Could not map that CAS to the portfolio model.")
            return 2
        del cas_data  # drop the in-memory CAS as soon as the model is built

    result = analyze(portfolio, reference)
    blob = result.model_dump_json(indent=2)
    found = find_pii(blob)
    if found:
        print(f"Refusing to print: output matched PII patterns {found}.")
        return 3
    print(blob)  # terminal only; nothing is written to disk
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
