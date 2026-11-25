"""Adapter from the shared contract access layer to the engine's ReferenceData.

This module contains NO loaders. Every dataset is obtained by calling the
functions in ``fundface.contract`` (the frozen v1.0 access layer shipped by Track
A). The only code here maps contract column names/units to the small, read-only
interface the analytics need:

* contract weights and TER are *percent* -> fractions (divide by 100);
* contract ``plan``/``option`` enums are lower-case -> title case;
* contract stock rows use ``stock_isin`` / ``canonical_name`` / ``weight_pct``.

Changing a column here means CONTRACT.md v1.0 was broken, not that this adapter
should guess.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date

import pandas as pd

from fundface.contract import (
    BENCHMARK,
    DEFAULT_MONTH,
    load_aliases,
    load_fund_master,
    load_holdings,
    load_nav_history,
    load_plan_isins,
    load_ter,
)

from .models import Holding, NavPoint, PlanIsinEntry
from .reference import ReferenceData


def _clean_text(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return None if text.lower() in {"", "nan", "none", "null"} else text


def _title(value: object) -> str | None:
    text = "" if value is None else str(value)
    return text.title() if text else None


def _as_date(value: object) -> date:
    if isinstance(value, date):
        return value
    return pd.to_datetime(value).date()


class ContractReference(ReferenceData):
    """ReferenceData backed by the contract's curated datasets."""

    _LOADERS = {
        "fund_master": load_fund_master,
        "plan_isins": load_plan_isins,
        "holdings": load_holdings,
        "nav_history": load_nav_history,
        "ter": load_ter,
        "aliases": load_aliases,
    }

    def __init__(self, month: str = DEFAULT_MONTH):
        self.month = month
        self._cache: dict[str, pd.DataFrame] = {}
        self._bench_id = str(BENCHMARK["scheme_id"])
        self._bench_amfi = str(BENCHMARK["amfi_code"])

    def _dataset(self, name: str) -> pd.DataFrame:
        if name not in self._cache:
            self._cache[name] = self._LOADERS[name](self.month)
        return self._cache[name]

    # -- scheme identity -------------------------------------------------
    def plan_isins(self) -> list[PlanIsinEntry]:
        alias_map: dict[str, list[str]] = defaultdict(list)
        for row in self._dataset("aliases").itertuples(index=False):
            alias_map[str(row.scheme_id)].append(str(row.variant_name))

        entries: list[PlanIsinEntry] = []
        for fund in self._dataset("fund_master").itertuples(index=False):
            sid = str(fund.scheme_id)
            plans = self._dataset("plan_isins")
            plan_rows = plans[plans["scheme_id"] == sid]
            isins = [str(v) for v in plan_rows["isin"].dropna().tolist()]
            amfi_codes = [
                str(v).strip() for v in plan_rows["amfi_code"].dropna().tolist()
                if str(v).strip()
            ]
            primary = plan_rows[plan_rows.get("plan", pd.Series(dtype=str)) == "direct"]
            source = primary if not primary.empty else plan_rows
            plan = _title(source.iloc[0]["plan"]) if not source.empty else None
            option = _title(source.iloc[0]["option"]) if not source.empty else None
            names = list(alias_map.get(sid, []))
            full_name = str(fund.scheme_name)
            names.append(full_name)
            if "(" in full_name:
                names.append(full_name.split("(")[0].strip())
            category = str(fund.category).lower()
            entries.append(
                PlanIsinEntry(
                    scheme_id=sid,
                    isins=isins,
                    amfi_codes=amfi_codes,
                    aliases=names,
                    plan=plan,
                    option=option,
                    is_index=("index" in category) or sid == self._bench_id,
                    benchmark_scheme_id=self._bench_id if sid == self._bench_id else None,
                )
            )
        return entries

    # -- holdings --------------------------------------------------------
    def holdings(self, scheme_id: str) -> list[Holding]:
        holdings = self._dataset("holdings")
        df = holdings[holdings["scheme_id"] == scheme_id]
        return [
            Holding(
                isin=str(row.stock_isin),
                name=_clean_text(row.canonical_name),
                industry=_clean_text(row.industry),
                weight=float(row.weight_pct) / 100.0,
                is_foreign=bool(row.is_foreign),
            )
            for row in df.itertuples(index=False)
        ]

    # -- NAV -------------------------------------------------------------
    def _nav_for(self, df: pd.DataFrame, scheme_ids: set[str]) -> dict[str, float]:
        if df.empty:
            return {}
        sub = df[df["scheme_id"].isin(scheme_ids) & (df["nav"] > 0)].copy()
        if sub.empty:
            return {}
        sub["_date"] = pd.to_datetime(sub["date"])
        latest = sub.sort_values("_date").groupby("scheme_id", as_index=False).tail(1)
        return {str(row.scheme_id): float(row.nav) for row in latest.itertuples(index=False)}

    def latest_nav(self, scheme_ids) -> dict[str, float]:
        return self._nav_for(self._dataset("nav_history"), set(scheme_ids))

    def nav_history(self, scheme_id: str, start: date, end: date) -> list[NavPoint]:
        nav = self._dataset("nav_history")
        df = nav[nav["scheme_id"] == scheme_id]
        return self._slice_nav(df, start, end)

    def _slice_nav(self, df: pd.DataFrame, start: date, end: date) -> list[NavPoint]:
        if df.empty:
            return []
        dates = pd.to_datetime(df["date"])
        sub = df[(dates >= pd.Timestamp(start)) & (dates <= pd.Timestamp(end))]
        return [
            NavPoint(date=_as_date(row.date), nav=float(row.nav))
            for row in sub.itertuples(index=False)
        ]

    def benchmark_nav_history(self, start: date, end: date) -> list[NavPoint]:
        nav = self._dataset("nav_history")
        df = nav[nav["is_benchmark"] == True]  # noqa: E712
        return self._slice_nav(df, start, end)

    # -- fees ------------------------------------------------------------
    def total_ter(self, scheme_id: str, plan: str) -> float | None:
        ter = self._dataset("ter")
        df = ter[
            (ter["scheme_id"] == scheme_id)
            & (ter["plan"] == (plan or "").lower())
        ]
        if df.empty:
            return None
        value = df.iloc[0]["total_ter_pct"]
        return None if pd.isna(value) else float(value) / 100.0

    def benchmark_ter(self) -> float | None:
        """Benchmark TER from the contract's additive 1.0.1 benchmark row.

        A provider without that row still returns None rather than inventing a
        number; the FEE stat does not depend on this method.
        """
        direct = self.total_ter(self._bench_id, "Direct")
        if direct is not None:
            return direct
        plans = self._dataset("plan_isins")
        plan_row = plans[plans["amfi_code"] == self._bench_amfi]
        if not plan_row.empty:
            sid = str(plan_row.iloc[0]["scheme_id"])
            return self.total_ter(sid, "Direct")
        return None

    def benchmark_scheme_id(self) -> str:
        return self._bench_id
