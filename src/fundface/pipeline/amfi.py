"""AMFI inputs: scheme-wise average AUM, TER and NAV history."""

from __future__ import annotations

import json
import re
import time
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
from amfipy import AMFIClient

TER_COLUMNS = [
    "month", "nsdl_code", "scheme_name", "plan", "ber", "brokerage",
    "transaction_cost", "statutory_levies", "total_ter",
]
NAV_COLUMNS = ["date", "amfi_code", "scheme_id", "nav", "plan", "option", "is_benchmark"]
from fundface.pipeline.config import INTERIM, RAW
from fundface.pipeline.io import save_raw

MONTHS = {m: i + 1 for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"]
)}
AUM_URL = "https://www.amfiindia.com/api/average-aum-schemewise"


def retry_call(fn: Any, *args: Any, attempts: int = 4, base: float = 1.5, **kwargs: Any) -> Any:
    """Retry a transient amfipy/network failure with exponential backoff."""
    import time

    last: Exception | None = None
    for attempt in range(attempts):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - transient network errors
            last = exc
            if attempt < attempts - 1:
                time.sleep(base * (2 ** attempt))
    assert last is not None
    raise last


def period_end(period: str) -> str:
    """'July - September 2026' -> '2026-09-30'."""
    m = re.search(r"-\s*([A-Za-z]+)\s+(\d{4})", period)
    if not m:
        return ""
    month, year = MONTHS.get(m.group(1).title()), int(m.group(2))
    if not month:
        return ""
    end = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    return (end.replace(day=1) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def select_aum_period(month: str, client: Any | None = None) -> tuple[int, int, str, str]:
    """Latest AAUM quarter whose end date is not after the holdings month."""
    client = client or AMFIClient()
    target = f"{month}-01"
    choices: list[tuple[str, int, int, str, str]] = []
    for fy in retry_call(client.aum.financial_years):
        periods = retry_call(client.aum.periods, fy["id"])
        for p in periods.get("periods", []):
            end = period_end(p["period"])
            if end and end <= target:
                choices.append((end, fy["id"], p["id"], p["period"], end))
    if not choices:
        raise RuntimeError(f"no AMFI AAUM period available for {month}")
    end, fy_id, period_id, label, as_of = max(choices)
    return fy_id, period_id, label, as_of


def fetch_aum(month: str) -> tuple[pd.DataFrame, dict[str, str]]:
    """Fetch (cached) scheme-wise AAUM and return one row per AMFI scheme code."""
    client = AMFIClient()
    fy_id, period_id, label, as_of = select_aum_period(month, client)
    name = f"AMFI_AAUM_schemewise_{fy_id}_{period_id}.json"
    dest = RAW / name
    if dest.exists():
        payload = json.loads(dest.read_text(encoding="utf-8"))
    else:
        payload = retry_call(
            client.aum.average_aum_schemewise,
            fy_id=fy_id, period_id=period_id, str_type="Categorywise", mf_id=0,
        )
        save_raw(
            name,
            json.dumps(payload, indent=1).encode("utf-8"),
            source="AMFI Average AUM (amfipy)",
            url=f"{AUM_URL}?strType=Categorywise&fyId={fy_id}&periodId={period_id}&MF_ID=0",
            notes=f"AAUM quarter {label}; scheme-wise, categorywise",
        )
    rows: list[dict[str, Any]] = []
    for group in payload:
        amc = group.get("Mfname", "")
        category = group.get("SchemeCat_Desc", "")
        for scheme in group.get("schemes", []):
            aum = scheme.get("AverageAumForTheMonth", {}) or {}
            value = aum.get("ExcludingFundOfFundsDomesticButIncludingFundOfFundsOverseas", 0) or 0
            rows.append({
                "amfi_code": str(scheme.get("AMFI_Code", "")).strip(),
                "aum_name": str(scheme.get("SchemeNAVName", "")).strip(),
                # AMFI reports AAUM in ₹ lakh; the contract stores ₹ crore.
                "aum_crore": float(value) / 100.0,
                "aum_amc": amc,
                "aum_category": category,
            })
    df = pd.DataFrame(rows)
    df = df[df["amfi_code"].str.fullmatch(r"\d+", na=False)]
    meta = {"period": label, "as_of": as_of, "fy_id": str(fy_id),
            "period_id": str(period_id), "scheme_rows": str(len(df))}
    return df, meta


# ------------------------------------------------------------------------- TER
TER_URL = "https://www.amfiindia.com/api/populate-te-rdata-revised"
TER_HEADERS = {
    "User-Agent": "fundface-research/0.1 (public-data pipeline)",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.amfiindia.com/ter-of-mf-schemes",
}


def fetch_ter(month: str, fetcher: Any | None = None) -> Path:
    """Fetch (or reuse) the AMFI TER workbook for a YYYY-MM month."""
    import requests

    # AMFI names files MM-YYYY and expects Month in that format too.
    yyyy, mm = month.split("-")
    amfi_month = f"{mm}-{yyyy}"
    candidates = [RAW / f"AMFI_TER_{amfi_month}.xlsx", RAW / f"AMFI_TER_{month}.xlsx"]
    for path in candidates:
        if path.exists():
            return path
    response = requests.get(
        TER_URL,
        params={"MF_ID": "All", "Month": amfi_month, "strCat": "-1", "strType": "-1", "excel": "true"},
        headers=TER_HEADERS, timeout=300,
    )
    response.raise_for_status()
    return save_raw(
        f"AMFI_TER_{amfi_month}.xlsx", response.content,
        source="AMFI TER (public API, endpoint from amfipy)",
        url=response.url,
        notes="2026 restructured TER: base + brokerage + transaction + statutory",
    )


def parse_ter(path: Path, month: str) -> pd.DataFrame:
    """Restructure AMFI's 2026 TER workbook into the contract `ter` schema."""
    raw = pd.read_excel(path, sheet_name=0)
    required = [
        "NSDL Scheme Code", "Scheme Name",
        "Regular Plan - Base Expense Ratio (BER) (%)",
        "Regular Plan - Brokerage cost (%)",
        "Regular Plan - Transaction Cost incurred for the purpose of execution of trade (%)",
        "Regular Plan - Statutory Levies (including GST) (%)",
        "Regular Plan - Total TER (%)",
        "Direct Plan - Base Expense Ratio (BER) (%)",
        "Direct Plan - Brokerage cost (%)",
        "Direct Plan - Transaction Cost incurred for the purpose of execution of trade (%)",
        "Direct Plan - Statutory Levies (including GST) (%)",
        "Direct Plan - Total TER (%)",
    ]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError(f"TER columns missing (2026 layout changed?): {missing}")
    # The TER file has one row per day per scheme; keep the last date per code.
    raw = raw.sort_values("TER Date").drop_duplicates("NSDL Scheme Code", keep="last")
    rows: list[dict[str, Any]] = []
    for plan, prefix in (("Regular", "Regular Plan - "), ("Direct", "Direct Plan - ")):
        part = raw[[
            "NSDL Scheme Code", "Scheme Name",
            prefix + "Base Expense Ratio (BER) (%)",
            prefix + "Brokerage cost (%)",
            prefix + "Transaction Cost incurred for the purpose of execution of trade (%)",
            prefix + "Statutory Levies (including GST) (%)",
            prefix + "Total TER (%)",
        ]].copy()
        part.columns = ["nsdl_code", "scheme_name", "ber", "brokerage",
                        "transaction_cost", "statutory_levies", "total_ter"]
        part["month"] = month
        part["plan"] = plan
        rows.append(part)
    out = pd.concat(rows, ignore_index=True)
    for col in ("ber", "brokerage", "transaction_cost", "statutory_levies", "total_ter"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    # nsdl_code is kept only in the interim join table; the contract has amfi_code.
    out["amfi_code"] = ""
    out["scheme_name"] = out["scheme_name"].astype(str).str.strip()
    out = out[TER_COLUMNS]
    return out


# ------------------------------------------------------------------ NAV history
def fetch_nav_history(
    scheme_plans: dict[str, dict[str, Any]],
    *,
    from_date: str,
    to_date: str,
    pause: float = 0.35,
) -> tuple[pd.DataFrame, list[str]]:
    """Daily NAV in the contract `nav_history` schema.

    `scheme_plans` maps a primary AMFI code to `{scheme_id, plan, option,
    is_benchmark}`. Responses are cached per code under data/interim/nav_history
    so a rerun resumes without re-fetching.
    """
    cache = INTERIM / "nav_history"
    cache.mkdir(parents=True, exist_ok=True)
    client = AMFIClient()
    rows: list[dict[str, Any]] = []
    missing: list[str] = []
    for code, meta in sorted(scheme_plans.items()):
        dest = cache / f"{code}.json"
        if dest.exists():
            payload = json.loads(dest.read_text(encoding="utf-8"))
        else:
            try:
                payload = retry_call(client.nav.history, sd_id=code,
                                     from_date=from_date, to_date=to_date, attempts=3)
            except Exception as exc:  # noqa: BLE001 - one bad scheme must not stop the run
                missing.append(f"{code}: {type(exc).__name__}: {exc}")
                continue
            dest.write_text(json.dumps(payload), encoding="utf-8")
            time.sleep(pause)
        groups = (payload or {}).get("nav_groups", []) if isinstance(payload, dict) else []
        for record in (groups[0].get("historical_records", []) if groups else []):
            value = record.get("nav")
            if value in (None, "", "-"):
                continue
            try:
                nav = float(str(value).replace(",", ""))
            except ValueError:
                continue
            if nav <= 0:
                continue
            d = str(record.get("date", ""))[:10]
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
                rows.append({
                    "date": d,
                    "amfi_code": str(code),
                    "scheme_id": str(meta.get("scheme_id") or ""),
                    "nav": nav,
                    "plan": str(meta.get("plan") or "unknown"),
                    "option": str(meta.get("option") or "unknown"),
                    "is_benchmark": bool(meta.get("is_benchmark", False)),
                })
    df = pd.DataFrame(rows, columns=NAV_COLUMNS)
    if not df.empty:
        df = df.drop_duplicates(["date", "amfi_code"], keep="last").sort_values(["amfi_code", "date"])
    return df, missing
