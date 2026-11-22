"""Print the 12 synthetic portfolios' stats as a Markdown table.

Usage: py -3.12 scripts/pressure_test.py
Purely synthetic data. Writes nothing to disk.
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

from fundface.engine import analyze  # noqa: E402
from portfolios import CASES  # noqa: E402
from synthetic import FakeReference  # noqa: E402


def main() -> None:
    print("| portfolio | DIV | RET | FEE | CON | DSC | RSK | overall | tier | archetype | unmapped |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for name, builder in CASES:
        result = analyze(builder(), FakeReference())
        s = result.stats
        cells = [
            name, str(s.DIV), str(s.RET), str(s.FEE), str(s.CON),
            str(s.DSC), str(s.RSK), str(result.overall), result.tier,
            result.archetype, str(len(result.unmapped_schemes)),
        ]
        print("| " + " | ".join(cells) + " |")

    print("\n## Notes and data needs\n")
    for name, builder in CASES:
        result = analyze(builder(), FakeReference())
        bits = []
        if result.unmapped_schemes:
            bits.append(f"unmapped: {len(result.unmapped_schemes)}")
        if result.data_needs:
            bits.append("needs: " + "; ".join(result.data_needs))
        odd = [w for w in result.warnings if "neutral" in w or "capped" in w or "excluded" in w]
        if odd:
            bits.append("flags: " + "; ".join(odd))
        if bits:
            print(f"- **{name}**: " + " | ".join(bits))


if __name__ == "__main__":
    main()
