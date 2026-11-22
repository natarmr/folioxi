"""Shared dataset access. Neither track may re-implement this."""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pydantic import ValidationError

from .schemas import CONTRACT_VERSION, DATASETS, DEFAULT_MONTH, SCHEMAS

_REPO = Path(__file__).resolve().parents[3]
DEFAULT_DATA_ROOT = _REPO / "tests" / "fixtures" / "curated"


def data_root() -> Path:
    """DATA_ROOT env var overrides the committed fixtures directory."""
    return Path(os.environ.get("DATA_ROOT", str(DEFAULT_DATA_ROOT))).resolve()


class ContractValidationError(ValueError):
    """Raised when a dataset does not satisfy the contract."""


def _py(value: Any) -> Any:
    """Convert pandas/numpy scalars and dates into plain Python values for pydantic."""
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.date()
    if isinstance(value, date):
        return value
    return value


def validate_dataset(name: str, df: pd.DataFrame) -> None:
    """Raise ContractValidationError if `df` violates the v1 schema.

    Extra columns are allowed (v1 changes are additive). Missing columns, duplicate
    primary keys, wrong nullability, wrong enums and out-of-range values are rejected.
    """
    if name not in SCHEMAS:
        raise ContractValidationError(f"unknown dataset {name!r}; have {list(SCHEMAS)}")
    spec = SCHEMAS[name]
    fields = set(spec.model.model_fields)
    missing = fields - set(df.columns)
    if missing:
        raise ContractValidationError(f"{name}: missing columns {sorted(missing)}")

    cols = list(df.columns)
    rows = [
        {col: _py(value) for col, value in zip(cols, values)}
        for values in df.itertuples(index=False, name=None)
    ]

    errors: list[str] = []
    for i, row in enumerate(rows[:2000]):
        try:
            spec.model.model_validate(row)
        except ValidationError as exc:
            errors.append(f"row {i}: {exc.errors()[0]['msg']}")
            if len(errors) >= 5:
                break
    if errors:
        raise ContractValidationError(f"{name}: " + "; ".join(errors))

    pk = list(spec.pk)
    if df.duplicated(pk).any():
        n = int(df.duplicated(pk).sum())
        raise ContractValidationError(f"{name}: {n} duplicate primary keys {pk}")


def validate_all(month: str = DEFAULT_MONTH) -> dict[str, str]:
    """Validate all datasets for a month; returns dataset -> error (empty if valid)."""
    out: dict[str, str] = {}
    for name in DATASETS:
        try:
            validate_dataset(name, load_dataset(name, month, validate=False))
        except ContractValidationError as exc:
            out[name] = str(exc)
    return out


def load_dataset(name: str, month: str = DEFAULT_MONTH, *, validate: bool = True) -> pd.DataFrame:
    path = data_root() / month / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{name} not found at {path} (DATA_ROOT={data_root()})")
    df = pd.read_parquet(path)
    if validate:
        validate_dataset(name, df)
    return df


def load_fund_master(month: str = DEFAULT_MONTH, *, validate: bool = True) -> pd.DataFrame:
    return load_dataset("fund_master", month, validate=validate)


def load_plan_isins(month: str = DEFAULT_MONTH, *, validate: bool = True) -> pd.DataFrame:
    return load_dataset("plan_isins", month, validate=validate)


def load_holdings(month: str = DEFAULT_MONTH, *, validate: bool = True) -> pd.DataFrame:
    return load_dataset("holdings", month, validate=validate)


def load_ter(month: str = DEFAULT_MONTH, *, validate: bool = True) -> pd.DataFrame:
    return load_dataset("ter", month, validate=validate)


def load_nav_history(month: str = DEFAULT_MONTH, *, validate: bool = True) -> pd.DataFrame:
    return load_dataset("nav_history", month, validate=validate)


def load_aliases(month: str = DEFAULT_MONTH, *, validate: bool = True) -> pd.DataFrame:
    return load_dataset("aliases", month, validate=validate)


def load_manifest(month: str = DEFAULT_MONTH) -> dict[str, Any]:
    path = data_root() / month / "manifest.json"
    if not path.exists():
        raise FileNotFoundError(f"manifest not found at {path}")
    return json.loads(path.read_text(encoding="utf-8"))
