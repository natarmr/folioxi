"""fundface analysis engine -- stateless, tested, privacy-first."""

from .analyze import SCHEMA_VERSION, Analytics, Result, analyze
from .api import create_app
from .benchmark import BenchmarkResult, replay_benchmark
from .contract_adapter import ContractReference
from .concentration import ConcentrationResult, concentration
from .discipline import DisciplineResult, sip_discipline
from .fees import FeeResult, fee_drag
from .ingest import portfolio_from_cas, portfolio_from_cdsl_cas, portfolio_from_manual
from .models import (
    Holding,
    ManualEntry,
    NavPoint,
    PlanIsinEntry,
    Portfolio,
    SchemeHolding,
    Transaction,
    TxnKind,
    UnmappedScheme,
)
from .overlap import OverlapResult, overlap_analytics, pairwise_overlap
from .privacy import find_pii
from .reference import ContractUnavailable, ReferenceData, get_reference
from .scoring import Rating, Stats
from .volatility import VolatilityResult, portfolio_volatility
from .xirr import XirrResult, npv, with_terminal_value, xirr, xirr_newton

__all__ = [
    "SCHEMA_VERSION",
    "create_app",
    "Analytics",
    "Result",
    "analyze",
    "BenchmarkResult",
    "replay_benchmark",
    "ContractReference",
    "ConcentrationResult",
    "concentration",
    "DisciplineResult",
    "sip_discipline",
    "FeeResult",
    "fee_drag",
    "portfolio_from_cas",
    "portfolio_from_cdsl_cas",
    "portfolio_from_manual",
    "Holding",
    "ManualEntry",
    "NavPoint",
    "PlanIsinEntry",
    "Portfolio",
    "SchemeHolding",
    "Transaction",
    "TxnKind",
    "UnmappedScheme",
    "OverlapResult",
    "overlap_analytics",
    "pairwise_overlap",
    "find_pii",
    "ContractUnavailable",
    "ReferenceData",
    "get_reference",
    "Rating",
    "Stats",
    "VolatilityResult",
    "portfolio_volatility",
    "XirrResult",
    "npv",
    "with_terminal_value",
    "xirr",
    "xirr_newton",
]

# Generated on demand to avoid importing pydantic.json_schema at package import.
def result_json_schema() -> dict:
    """Return the JSON Schema for :class:`Result`."""
    return Result.model_json_schema()
