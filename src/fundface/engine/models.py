"""Internal types for the analysis engine.

Privacy contract for this module: only *public* identifiers survive here. Investor
name / PAN / email / phone / address, folio numbers and advisor codes from a CAS are
never copied into these models. Fund ISINs, public fund names and dated money movements
are kept because they are required to compute the stats.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TxnKind(str, Enum):
    """The eight transaction flavours a CAMS/KFintech CAS can contain."""

    PURCHASE = "purchase"
    SIP = "sip"
    SWITCH_IN = "switch_in"
    DIVIDEND_REINVEST = "dividend_reinvest"
    REDEMPTION = "redemption"
    SWITCH_OUT = "switch_out"
    DIVIDEND_PAYOUT = "dividend_payout"


#: Money moving from the investor into the fund (a negative investor cash flow).
OUTFLOW_KINDS = frozenset(
    {TxnKind.PURCHASE, TxnKind.SIP, TxnKind.SWITCH_IN, TxnKind.DIVIDEND_REINVEST}
)
#: Money moving from the fund back to the investor (a positive investor cash flow).
INFLOW_KINDS = frozenset(
    {TxnKind.REDEMPTION, TxnKind.SWITCH_OUT, TxnKind.DIVIDEND_PAYOUT}
)


class Transaction(BaseModel):
    """One dated money movement, reduced to the fields the analytics need."""

    model_config = ConfigDict(frozen=True)

    date: date
    kind: TxnKind
    units: float = 0.0
    amount: float = 0.0
    price: float | None = None
    unit_balance: float | None = None

    @property
    def cashflow(self) -> float:
        """Investor-perspective cash flow: negative for money paid in."""
        return self.amount if self.kind in INFLOW_KINDS else -self.amount


class UnmappedScheme(BaseModel):
    """A CAS scheme we could not join to a canonical scheme_id.

    We report these rather than dropping them, so the caller can see exactly what
    the engine did not understand. No folio or investor data is stored here.
    """

    model_config = ConfigDict(frozen=True)

    scheme_name: str
    isin: str | None = None
    plan: str | None = None
    reason: str


class SchemeHolding(BaseModel):
    """A single scheme as held by the investor, with its transaction tape."""

    scheme_id: str | None
    scheme_name: str
    isin: str | None = None
    plan: str | None = None
    option: str | None = None
    is_index: bool = False
    transactions: list[Transaction] = Field(default_factory=list)
    closing_units: float = 0.0
    nav: float | None = None
    value: float = 0.0

    @property
    def net_invested(self) -> float:
        """Sum of investor cash flows while the position was open (excl. terminal value)."""
        return sum(t.cashflow for t in self.transactions)


class Portfolio(BaseModel):
    """The internal portfolio model produced by ingestion."""

    schemes: list[SchemeHolding]
    unmapped_schemes: list[UnmappedScheme]
    valuation_date: date
    source: str  # "cas" or "manual"
    warnings: list[str] = Field(default_factory=list)

    @property
    def total_value(self) -> float:
        return sum(s.value for s in self.schemes)

    @property
    def mapped_schemes(self) -> list[SchemeHolding]:
        return [s for s in self.schemes if s.scheme_id is not None]


# ---------------------------------------------------------------------------
# Reference-data types. These mirror the contract access layer's public shape.
# The engine never loads files itself; it receives these through ReferenceData.
# ---------------------------------------------------------------------------


class PlanIsinEntry(BaseModel):
    """One canonical scheme and all the ways a CAS can name it."""

    scheme_id: str
    isins: list[str] = Field(default_factory=list)
    amfi_codes: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    plan: str | None = None
    option: str | None = None
    is_index: bool = False
    benchmark_scheme_id: str | None = None


class Holding(BaseModel):
    """One stock row from a scheme's monthly disclosure."""

    isin: str
    name: str | None = None
    industry: str | None = None
    weight: float  # fraction of NAV, 0..1
    is_foreign: bool = False


class NavPoint(BaseModel):
    date: date
    nav: float


class ManualEntry(BaseModel):
    """A friction-free manual 2-3 fund entry (no CAS file)."""

    scheme_name: str
    isin: str | None = None
    plan: str | None = None
    option: str | None = None
    units: float
    nav: float | None = None
    # Optional: without dated purchases, XIRR / RET / DSC are not computable and
    # the Result says so (no proxy is invented).
    purchases: list[dict[str, Any]] = Field(default_factory=list)
