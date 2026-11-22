"""Pydantic row schemas and dataset metadata for contract v1.0.

The models are the single source of truth for columns, dtypes and nullability.
`SchemaSpec.pk` adds the primary-key rule that cannot be expressed on a single row.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

CONTRACT_VERSION = "1.0"
DEFAULT_MONTH = "2026-10"

BENCHMARK = {
    "scheme_id": "BENCH_NIFTY50_HDFC_DG",
    "amfi_code": "119063",
    "name": "HDFC Nifty 50 Index Fund - Direct Plan - Growth Option",
}


class FundMaster(BaseModel):
    scheme_id: str
    amc: str
    scheme_name: str
    category: str
    subcategory: str | None = None
    is_equity: bool
    aum_cr: float | None = None
    aum_asof: date | None = None
    equity_weight_sum_pct: float = Field(ge=0, le=100)
    residual_pct: float = Field(ge=-5, le=100)
    is_benchmark: bool


class PlanIsin(BaseModel):
    mapping_id: str
    scheme_id: str
    amfi_code: str
    isin: str | None = None
    key_type: Literal["growth_isin", "reinvestment_isin", "amfi_code_only"]
    plan: Literal["direct", "regular", "unknown"]
    option: Literal["growth", "idcw", "other", "unknown"]


class Holding(BaseModel):
    month: str
    scheme_id: str
    stock_isin: str
    raw_name: str
    canonical_name: str
    industry: str | None = None
    weight_pct: float = Field(gt=0, le=100)
    quantity: float | None = None
    market_value_lakhs: float | None = None
    instrument_type: Literal["equity", "foreign", "reit_invit", "other"]
    is_foreign: bool
    source_row: int | None = None


class TerRow(BaseModel):
    month: str
    scheme_id: str
    plan: Literal["direct", "regular"]
    base_ter_pct: float | None = None
    brokerage_pct: float | None = None
    transaction_cost_pct: float | None = None
    statutory_levies_pct: float | None = None
    total_ter_pct: float = Field(ge=0)


class NavRow(BaseModel):
    date: date
    amfi_code: str
    scheme_id: str | None = None
    nav: float = Field(gt=0)
    plan: Literal["direct", "regular", "unknown"]
    option: Literal["growth", "idcw", "other", "unknown"]
    is_benchmark: bool


class Alias(BaseModel):
    variant_name: str
    scheme_id: str
    match_score: float = Field(ge=0, le=1)
    method: Literal["fuzzy", "manual", "erstwhile", "variant"]


@dataclass(frozen=True)
class SchemaSpec:
    model: type[BaseModel]
    pk: tuple[str, ...]
    description: str


SCHEMAS: dict[str, SchemaSpec] = {
    "fund_master": SchemaSpec(FundMaster, ("scheme_id",), "one row per underlying portfolio"),
    "plan_isins": SchemaSpec(PlanIsin, ("mapping_id",), "CAS ISIN/AMFI-code -> portfolio"),
    "holdings": SchemaSpec(Holding, ("month", "scheme_id", "stock_isin"), "equity-like holdings only"),
    "ter": SchemaSpec(TerRow, ("month", "scheme_id", "plan"), "post-2026 TER components"),
    "nav_history": SchemaSpec(NavRow, ("date", "amfi_code"), "daily NAV + benchmark"),
    "aliases": SchemaSpec(Alias, ("variant_name",), "scheme-name drift resolution"),
}

DATASETS = tuple(SCHEMAS)
