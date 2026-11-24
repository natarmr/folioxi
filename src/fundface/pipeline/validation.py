"""Validation with explicit hard/warn levels and a bad-month guard."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from fundface.contract import ContractValidationError, validate_dataset
from fundface.contract.schemas import SCHEMAS
from fundface.pipeline.config import ROW_DRIFT, WEIGHT_SUM_PCT

HOLDINGS_COLUMNS = list(SCHEMAS["holdings"].model.model_fields)

LEVELS: dict[str, str] = {
    "weight_sum": "hard",
    "isin_format": "hard",
    "duplicate_isin": "hard_unless_aggregated",
    "contract_holdings": "hard",
    "positive_weight": "hard",
    "row_drift": "warn",
    "coverage_holdings": "warn",
    "coverage_ter": "warn",
    "coverage_nav": "warn",
    "coverage_benchmark": "hard",
    "nav_cadence": "hard",
}
THRESHOLDS: dict[str, str] = {
    "weight_sum": f"{WEIGHT_SUM_PCT[0]}..{WEIGHT_SUM_PCT[1]} pct of NAV",
    "isin_format": "^[A-Z]{2}[A-Z0-9]{9}[0-9]$",
    "duplicate_isin": "aggregated by sum before validation",
    "row_drift": f"+/-{int(ROW_DRIFT * 100)}% vs previous month",
    "contract_holdings": "fundface.contract.validate_dataset('holdings')",
    "positive_weight": "0 < weight_pct <= 100",
    "nav_cadence": ">=200 distinct NAV dates and median gap <=7 days in trailing 365 days",
}


def _check(scope: str, scheme_id: str, check: str, status: str,
           value: Any, detail: str) -> dict[str, Any]:
    return {
        "scope": scope, "scheme_id": scheme_id, "check": check,
        "level": LEVELS[check], "status": status, "value": value,
        "threshold": THRESHOLDS.get(check, ""), "detail": detail,
    }


def nav_cadence_checks(
    nav: pd.DataFrame,
    month: str,
    *,
    min_dates: int = 200,
    max_median_gap: int = 7,
) -> list[dict[str, Any]]:
    """Reject month-end-sampled NAV history before it can skew RET and RSK."""
    if nav is None or nav.empty:
        return [_check("run", "", "nav_cadence", "fail", 0, "no NAV rows")]
    dates = pd.to_datetime(nav["date"], errors="coerce").dropna().sort_values().unique()
    try:
        end = pd.Timestamp(month) + pd.offsets.MonthEnd(0)
    except Exception:
        end = pd.Timestamp(dates[-1])
    start = end - pd.Timedelta(days=365)
    window = sorted(pd.Timestamp(d) for d in dates if start <= pd.Timestamp(d) <= end)
    n_dates = len(window)
    gaps = [(window[i] - window[i - 1]).days for i in range(1, len(window))]
    median_gap = float(pd.Series(gaps).median()) if gaps else float("inf")
    ok = n_dates >= min_dates and median_gap <= max_median_gap
    return [_check(
        "run", "", "nav_cadence", "pass" if ok else "fail",
        {"dates": n_dates, "median_gap_days": median_gap},
        f"trailing 365 days ending {end.date()}; expected daily trading series",
    )]


def check_scheme(df: pd.DataFrame, *, prev_count: int | None = None) -> tuple[list[dict[str, Any]], bool]:
    checks: list[dict[str, Any]] = []
    sid = str(df["scheme_id"].iloc[0]) if len(df) else ""
    low, high = WEIGHT_SUM_PCT
    total = float(df["weight_pct"].sum()) if len(df) else 0.0
    ok = low <= total <= high
    checks.append(_check("scheme", sid, "weight_sum", "pass" if ok else "fail",
                         round(total, 2), "equity-like % of NAV; residual is cash/debt/derivatives"))
    bad = int((~df["stock_isin"].astype(str).str.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", na=False)).sum()) if len(df) else 0
    checks.append(_check("scheme", sid, "isin_format", "pass" if bad == 0 else "fail", bad,
                         "12-character stock ISIN"))
    nonpos = int((pd.to_numeric(df["weight_pct"], errors="coerce") <= 0).sum()) if len(df) else 0
    checks.append(_check("scheme", sid, "positive_weight", "pass" if nonpos == 0 else "fail", nonpos,
                         "zero or negative weights are dropped before validation"))
    if prev_count is not None and prev_count > 0:
        drift = abs(len(df) - prev_count) / prev_count
        checks.append(_check("scheme", sid, "row_drift",
                             "warn" if drift > ROW_DRIFT else "pass", round(drift, 4),
                             f"current={len(df)} previous={prev_count}"))
    hard = any(c["status"] == "fail" for c in checks)
    return checks, hard


def prepare_holdings(holdings: pd.DataFrame, *, month: str) -> tuple[pd.DataFrame, int]:
    """Drop non-positive weights and aggregate duplicate (scheme, ISIN) pairs."""
    df = holdings.copy()
    df = df[pd.to_numeric(df["weight_pct"], errors="coerce") > 0]
    dupes = int(df.duplicated(["month", "scheme_id", "stock_isin"]).sum())
    if dupes:
        first = df.drop_duplicates(["month", "scheme_id", "stock_isin"], keep="first")
        sums = df.groupby(["month", "scheme_id", "stock_isin"], as_index=False)["weight_pct"].sum()
        first = first.drop(columns=["weight_pct"])
        df = sums.merge(first, on=["month", "scheme_id", "stock_isin"], how="left")
    df["source_row"] = pd.to_numeric(df["source_row"], errors="coerce").astype("Int64")
    return df[HOLDINGS_COLUMNS].reset_index(drop=True), dupes


def validate_run(
    *, month: str, holdings: pd.DataFrame, previous: pd.DataFrame | None,
    fund_master: pd.DataFrame, ter_codes: set[str], nav_ids: set[str],
    run_id: str, exceptions: dict[str, str] | None = None,
    nav_history: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Validate, replace hard-failed schemes with last month's rows, and report."""
    exceptions = dict(exceptions or {})
    checks: list[dict[str, Any]] = []
    prev_counts: dict[str, int] = {}
    if previous is not None and not previous.empty:
        prev_counts = previous.groupby("scheme_id").size().to_dict()

    try:
        validate_dataset("holdings", holdings)
        ok, detail = True, "official contract validator"
    except ContractValidationError as exc:
        ok, detail = False, str(exc)[:600]
    checks.append(_check("run", "", "contract_holdings", "pass" if ok else "fail",
                         0 if ok else 1, detail))
    if nav_history is not None:
        checks.extend(nav_cadence_checks(nav_history, month))

    good: list[pd.DataFrame] = []
    replaced: list[str] = []
    failed: list[str] = []
    for sid, group in holdings.groupby("scheme_id", sort=False):
        sc, hard = check_scheme(group, prev_count=prev_counts.get(str(sid)))
        checks.extend(sc)
        if hard:
            failed.append(str(sid))
            prev = previous[previous["scheme_id"] == sid] if previous is not None else None
            if prev is not None and not prev.empty:
                good.append(prev.copy())
                replaced.append(str(sid))
                exceptions[str(sid)] = "hard check failed; kept previous month's rows"
            else:
                exceptions[str(sid)] = "hard check failed; no previous month available, row dropped"
        else:
            good.append(group)
    clean = (pd.concat(good, ignore_index=True) if good
             else holdings.iloc[0:0][HOLDINGS_COLUMNS].copy())

    have = set(clean["scheme_id"].astype(str))
    for row in fund_master.itertuples(index=False):
        sid = str(row.scheme_id)
        if bool(row.is_benchmark):
            continue  # benchmark is a NAV series, not a disclosure-backed portfolio
        if not bool(row.is_equity) and sid not in have:
            # NAV-only watchlist funds (ETF/gold) have no equity disclosure by design.
            continue
        for check, present, detail in (
            ("coverage_holdings", sid in have, "no holdings rows in curated output"),
            ("coverage_ter", sid in ter_codes, "no TER row mapped to this portfolio"),
            ("coverage_nav", sid in nav_ids, "no NAV history for this portfolio"),
        ):
            if not present:
                checks.append(_check("run", sid, check, "warn", False, detail))
                exceptions.setdefault(sid, detail)

    bench = fund_master[fund_master["is_benchmark"].astype(bool)]
    bench_ok = not bench.empty and str(bench.iloc[0]["scheme_id"]) in nav_ids
    checks.append(_check("run", str(bench.iloc[0]["scheme_id"]) if not bench.empty else "",
                         "coverage_benchmark", "pass" if bench_ok else "fail", bench_ok,
                         "benchmark NAV series present"))

    report = {
        "month": month,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "run_id": run_id,
        "totals": {
            "hard_fail": sum(c["status"] == "fail" and c["level"] != "hard_unless_aggregated" for c in checks),
            "warn": sum(c["status"] == "warn" for c in checks),
            "passed": sum(c["status"] == "pass" for c in checks),
        },
        "checks": checks,
        "exceptions": [{"scheme_id": k, "reason": v} for k, v in sorted(exceptions.items())],
        "replaced_from_previous": replaced,
        "hard_failed_schemes": failed,
        "levels": LEVELS,
        "thresholds": THRESHOLDS,
    }
    return clean, report


def write_quality_report(report: dict[str, Any], month_dir: Path) -> None:
    month_dir.mkdir(parents=True, exist_ok=True)
    (month_dir / "quality_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    total = report["totals"]
    lines = [
        f"# Quality report — {report['month']}", "",
        f"Run `{report['run_id']}` at {report['generated_at']}.", "",
        f"- Hard failures: **{total['hard_fail']}**",
        f"- Warnings: **{total['warn']}**",
        f"- Passed checks: **{total['passed']}**", "",
        "## Failed or replaced schemes", "",
    ]
    if report["hard_failed_schemes"]:
        for sid in report["hard_failed_schemes"]:
            reason = next((e["reason"] for e in report["exceptions"] if e["scheme_id"] == sid), "hard check failed")
            lines.append(f"- `{sid}` — {reason}")
    else:
        lines.append("- none")
    lines += ["", "## Levels", ""]
    for check, level in LEVELS.items():
        lines.append(f"- `{check}`: {level}" + (f" ({THRESHOLDS[check]})" if check in THRESHOLDS else ""))
    (month_dir / "quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
