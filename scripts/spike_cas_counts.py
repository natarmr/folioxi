"""Dev-only: print aggregate CAS parse counts only (no names or descriptions)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spike_extract_lines import _passwords  # noqa: E402

import casparser  # noqa: E402


def main() -> None:
    pdf = Path(sys.argv[1])
    data = None
    for password in _passwords():
        try:
            data = casparser.read_cas_pdf(str(pdf), password)
            break
        except Exception:
            continue
    if data is None:
        print(json.dumps({"error": "no configured password parsed that PDF"}))
        return
    per_scheme = [len(s.transactions) for f in data.folios for s in f.schemes]
    kinds: dict[str, int] = {}
    for f in data.folios:
        for s in f.schemes:
            for t in s.transactions:
                kinds[str(t.type)] = kinds.get(str(t.type), 0) + 1
    print(json.dumps({
        "folios": len(data.folios),
        "schemes": len(per_scheme),
        "transactions": sum(per_scheme),
        "per_scheme_txn_counts": per_scheme,
        "per_scheme_types": [[str(t.type).split(".")[-1] for t in s.transactions] for f in data.folios for s in f.schemes],
        "kinds": dict(sorted(kinds.items())),
        "misc_shapes": [__import__("re").sub(r"[A-Za-z]", "A", __import__("re").sub(r"\d", "9", str(t.description)))[:40]
                        for f in data.folios for s in f.schemes for t in s.transactions if str(t.type).endswith("MISC")],
        "warnings": len(data.parse_warnings),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
