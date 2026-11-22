"""Shared, frozen data contract for fundface Tracks A and B (v1.0)."""

from .loader import (
    DEFAULT_DATA_ROOT,
    ContractValidationError,
    data_root,
    load_aliases,
    load_dataset,
    load_fund_master,
    load_holdings,
    load_manifest,
    load_nav_history,
    load_plan_isins,
    load_ter,
    validate_all,
    validate_dataset,
)
from .schemas import CONTRACT_VERSION, DATASETS, DEFAULT_MONTH, SCHEMAS, BENCHMARK

__all__ = [
    "CONTRACT_VERSION",
    "DATASETS",
    "DEFAULT_MONTH",
    "DEFAULT_DATA_ROOT",
    "BENCHMARK",
    "SCHEMAS",
    "ContractValidationError",
    "data_root",
    "load_dataset",
    "load_fund_master",
    "load_plan_isins",
    "load_holdings",
    "load_ter",
    "load_nav_history",
    "load_aliases",
    "load_manifest",
    "validate_dataset",
    "validate_all",
]
