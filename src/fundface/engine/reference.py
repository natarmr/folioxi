"""The seam between the engine and Track A's shared contract access layer.

The engine NEVER reads reference files itself. It declares the small read-only
interface it needs (``ReferenceData``) and obtains an implementation from the
contract package. In tests we inject a synthetic provider; in production the
single line in :func:`get_reference` is the only import from ``fundface.contract``.

If Track A's contract exposes a differently named factory, only that one line
needs to change -- no analytical code is coupled to file formats or paths.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date
from typing import Protocol, runtime_checkable

from .models import Holding, NavPoint, PlanIsinEntry


class ContractUnavailable(RuntimeError):
    """Raised when the shared contract access layer is not present yet."""


@runtime_checkable
class ReferenceData(Protocol):
    """Read-only view of the monthly reference bundle the engine is allowed to use."""

    def plan_isins(self) -> Sequence[PlanIsinEntry]:
        """All canonical schemes and their CAS ISINs / name aliases."""
        ...

    def holdings(self, scheme_id: str) -> Sequence[Holding]:
        """Equity holdings (fractions of NAV) for a canonical scheme."""
        ...

    def latest_nav(self, scheme_ids: Iterable[str]) -> dict[str, float]:
        """Latest valid NAV per canonical scheme id."""
        ...

    def nav_history(
        self, scheme_id: str, start: date, end: date
    ) -> Sequence[NavPoint]:
        """Daily NAV history for a scheme over an inclusive date window."""
        ...

    def total_ter(self, scheme_id: str, plan: str) -> float | None:
        """Total TER (fraction, e.g. 0.0215) for the held plan, Oct 2026."""
        ...

    def benchmark_nav_history(self, start: date, end: date) -> Sequence[NavPoint]:
        """Daily NAV history of the Nifty 50 index fund used as benchmark."""
        ...

    def benchmark_ter(self) -> float | None:
        """Total TER (fraction) of that same benchmark index fund."""
        ...

    def benchmark_scheme_id(self) -> str | None:
        """Canonical scheme id of the benchmark fund, if it is in the universe."""
        ...


def get_reference() -> ReferenceData:
    """Resolve the default contract provider.

    Kept lazy so importing the engine never requires the contract package (and
    so a caller can inject a fake provider for tests or for the local script).
    """
    try:
        from fundface.contract import get_reference_data  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - depends on Track A landing the package
        raise ContractUnavailable(
            "The shared contract access layer (fundface.contract.get_reference_data) "
            "is not available. Pass a ReferenceData provider explicitly or wait for "
            "Track A's contract-v1.0 to land."
        ) from exc
    return get_reference_data()
