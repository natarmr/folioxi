"""Build the portfolio-level universe from AMFI AAUM + NAVAll.

Returns a candidate `fund_master` (before holdings sums are known) and the
contract's `plan_isins` CAS join table.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from fundface.eda.nav import parse_navall
from fundface.pipeline.config import (
    AMC_BY_NAME, EQUITY_CATEGORY, RAW, SEGREGATED_RE, TARGET_AMCS, UNIVERSE_SIZE,
    WATCHLIST,
)

PLAN_RE = re.compile(r"\b(direct|regular|institutional)\s+plan\b", re.I)
OPTION_RE = re.compile(
    r"\b(growth|idcw|dividend|payout|reinvestment|bonus|cumulative|annual|half yearly|quarterly)\b",
    re.I,
)
BENCH_RE = re.compile(r"nifty\s*50.*index|index\s*fund.*nifty\s*50", re.I)
BENCH_EXCLUDE_RE = re.compile(r"value\s*20|next\s*50|equal\s*weight|low\s*volatility|energy|pharma", re.I)
# NAVAll files debt index funds under the same "Other Scheme - Index Funds" label
# as equity index funds. They are out of v1 scope even though the label says index.
DEBT_INDEX_RE = re.compile(
    r"\bbond\b|\bsdl\b|g[-\s]*sec|gilt|crisil|\bdebt\b|maturity|fixed\s+income|treasury",
    re.I,
)


def base_name(name: str) -> str:
    """Strip plan and option tokens from a NAVAll scheme name."""
    s = re.sub(r"\([^)]*erstwhile[^)]*\)", " ", str(name), flags=re.I)
    s = PLAN_RE.sub(" ", s)
    s = OPTION_RE.sub(" ", s)
    s = re.sub(r"-", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _plan(value: str) -> str:
    v = str(value).lower()
    if "regular" in v:
        return "regular"
    if "direct" in v:
        return "direct"
    return "unknown"


def _option(value: str) -> str:
    v = str(value).lower()
    if "growth" in v or "cumulative" in v:
        return "growth"
    if "idcw" in v or "dividend" in v:
        return "idcw"
    return "other" if v else "unknown"


def _watchlist_entries(nav: pd.DataFrame, aum: pd.DataFrame, aum_meta: dict[str, str]
                       ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Force-include public CAS ISINs outside the five-AMC top-150 screen.

    Equity/index funds are marked `is_equity=True` and need a disclosure parser;
    ETF/gold funds are `is_equity=False` and are valued from NAV only.
    """
    wanted = set(WATCHLIST)
    rows = nav[
        nav["isin_growth"].astype(str).str.upper().isin(wanted)
        | nav["isin_reinvest"].astype(str).str.upper().isin(wanted)
    ].drop_duplicates("scheme_code", keep="first")
    candidates: list[dict[str, Any]] = []
    plans: list[dict[str, Any]] = []
    for _, r in rows.iterrows():
        growth = str(r.get("isin_growth") or "").strip().upper()
        isin = growth if growth in WATCHLIST else str(r.get("isin_reinvest") or "").strip().upper()
        mode = WATCHLIST.get(isin)
        if not mode:
            continue
        code = str(r["scheme_code"])
        name = base_name(r["scheme_name"])
        category = re.sub(r"^Open Ended Schemes\(|\)$", "", str(r["category"])).strip()
        candidates.append({
            "scheme_id": isin,
            "amc": AMC_BY_NAME.get(str(r["amc"]), "OTHER"),
            "scheme_name": name,
            "category": category,
            "subcategory": str(r["category"]).strip(),
            "is_equity": mode == "holdings",
            "aum_cr": float(aum.loc[aum["amfi_code"] == code, "aum_crore"].sum()),
            "aum_asof": pd.to_datetime(aum_meta["as_of"]).date(),
            "amfi_code": code,
            "nav_isin": isin,
            "disclosure_hint": name.lower(),
        })
        for col, key_type in (("isin_growth", "growth_isin"),
                              ("isin_reinvest", "reinvestment_isin")):
            value = str(r.get(col) or "").strip().upper()
            if not re.fullmatch(r"INF[A-Z0-9]{9}", value):
                value, key_type = None, "amfi_code_only"
            plans.append({
                "mapping_id": f"{code}|{value or 'NA'}",
                "scheme_id": isin,
                "amfi_code": code,
                "isin": value,
                "key_type": key_type,
                "plan": _plan(r["plan"]),
                "option": _option(r["option"]),
            })
    return candidates, plans


def build_universe(aum: pd.DataFrame, aum_meta: dict[str, str], *,
                   size: int = UNIVERSE_SIZE) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    nav = parse_navall(RAW / "NAVAll.txt")
    eq = nav[nav["category"].str.contains(EQUITY_CATEGORY, case=False, na=False, regex=True)].copy()
    stats: dict[str, Any] = {"navall_rows": len(nav), "equity_rows_raw": len(eq)}
    idx_rows = eq["category"].str.contains("Index Fund", case=False, na=False)
    debt_idx = idx_rows & eq["scheme_name"].str.contains(DEBT_INDEX_RE, na=False)
    stats["debt_index_rows_excluded"] = int(debt_idx.sum())
    eq = eq[~debt_idx]
    stats["equity_rows"] = len(eq)
    eq = eq[~eq["scheme_name"].str.contains(SEGREGATED_RE, case=False, na=False, regex=True)]
    latest = eq.copy()
    latest["dt"] = pd.to_datetime(latest["nav_date"], format="%d-%b-%Y", errors="coerce")
    latest = latest.sort_values("dt").drop_duplicates("scheme_code", keep="last")
    latest = latest[pd.to_numeric(latest["nav"], errors="coerce") > 0]
    latest = latest[latest["amc"].isin(TARGET_AMCS.values())]
    latest["growth_isin"] = latest["isin_growth"].astype(str).str.strip().str.upper()
    latest = latest[latest["growth_isin"].str.fullmatch(r"INF[A-Z0-9]{9}", na=False)]
    stats["with_growth_isin"] = int(len(latest))
    latest["portfolio_key"] = latest["scheme_name"].map(base_name).str.lower()
    latest = latest.rename(columns={"scheme_code": "amfi_code"})
    latest = latest.merge(aum, on="amfi_code", how="left")
    stats["with_aum"] = int(latest["aum_crore"].notna().sum())
    latest["aum_crore"] = latest["aum_crore"].fillna(0.0)
    latest["is_growth"] = latest.apply(lambda r: _option(f"{r['plan']} {r['option']}") == "growth", axis=1)
    latest["is_regular"] = latest["plan"].map(_plan).eq("regular")

    candidates: list[dict[str, Any]] = []
    plan_rows: list[dict[str, Any]] = []
    for (amc, key), group in latest.groupby(["amc", "portfolio_key"], sort=False):
        order = group.sort_values(["is_regular", "is_growth", "nav"], ascending=[False, False, False])
        primary = order.iloc[0]
        scheme_id = primary["growth_isin"] or f"AMFI{primary['amfi_code']}"
        category = re.sub(r"^Open Ended Schemes\(|\)$", "", str(primary["category"])).strip()
        candidates.append({
            "scheme_id": scheme_id,
            "amc": AMC_BY_NAME.get(amc, "OTHER"),
            "scheme_name": base_name(primary["scheme_name"]),
            "category": category,
            "subcategory": str(primary["category"]).strip(),
            "is_equity": True,
            "aum_cr": float(group["aum_crore"].sum()),
            "aum_asof": pd.to_datetime(aum_meta["as_of"]).date(),
            "amfi_code": str(primary["amfi_code"]),
            "nav_isin": scheme_id if scheme_id.startswith("INF") else "",
            "disclosure_hint": base_name(primary["scheme_name"]).lower(),
        })
        for _, r in group.iterrows():
            code = str(r["amfi_code"])
            for col, key_type in (("growth_isin", "growth_isin"), ("isin_reinvest", "reinvestment_isin")):
                isin = str(r[col] or "").strip().upper()
                if not re.fullmatch(r"INF[A-Z0-9]{9}", isin):
                    if key_type == "amfi_code_only":
                        continue
                    isin = None
                    key_type = "amfi_code_only"
                plan_rows.append({
                    "mapping_id": f"{code}|{isin or 'NA'}",
                    "scheme_id": scheme_id,
                    "amfi_code": code,
                    "isin": isin,
                    "key_type": key_type,
                    "plan": _plan(r["plan"]),
                    "option": _option(r["option"]),
                })

    cands = pd.DataFrame(candidates)
    cands = cands.sort_values("aum_cr", ascending=False).reset_index(drop=True).head(size)

    watch_cands, watch_plans = _watchlist_entries(nav, aum, aum_meta)
    already = set(cands["scheme_id"])
    watch_cands = [w for w in watch_cands if w["scheme_id"] not in already]
    if watch_cands:
        watch_ids = {w["scheme_id"] for w in watch_cands}
        cands = pd.concat([cands, pd.DataFrame(watch_cands)], ignore_index=True)
        plan_rows.extend(w for w in watch_plans if w["scheme_id"] in watch_ids)
    stats["watchlist_added"] = len(watch_cands)

    plans = pd.DataFrame(plan_rows)
    plans = plans[plans["scheme_id"].isin(set(cands["scheme_id"]))]
    plans = plans.drop_duplicates("mapping_id").reset_index(drop=True)
    # Drop "amfi_code_only" rows when a real ISIN row exists for the same code.
    with_isin = set(plans.loc[plans["isin"].notna(), "amfi_code"])
    plans = plans[~(plans["isin"].isna() & plans["amfi_code"].isin(with_isin))].reset_index(drop=True)
    stats.update({
        "portfolios_found": int(latest["portfolio_key"].nunique()),
        "selected": int(len(cands)),
        "plan_rows": int(len(plans)),
        "amc_counts": cands["amc"].value_counts().to_dict(),
        "global_benchmark_hint": bool((cands["scheme_name"].str.contains(BENCH_RE, na=False)
                                       & ~cands["scheme_name"].str.contains(BENCH_EXCLUDE_RE, na=False)).any()),
    })
    return cands, plans, stats
