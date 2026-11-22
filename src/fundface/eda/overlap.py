"""Portfolio overlap primitives.

Overlap of two funds is the sum, over stocks held by both, of the smaller of the two
weights. It answers: "what fraction of the two portfolios is invested in the same
companies?" A value of 0 means no shared stocks; 1 (or 100%) means one portfolio is
fully contained in the other. Weights are fractions of NAV (0-1).
"""

from __future__ import annotations

from collections.abc import Mapping


def pairwise_overlap(
    weights_a: Mapping[str, float], weights_b: Mapping[str, float]
) -> float:
    """Return sum of min(weight_a, weight_b) over shared stock identifiers."""
    return sum(
        min(weights_a[isin], weights_b[isin])
        for isin in weights_a.keys() & weights_b.keys()
    )
