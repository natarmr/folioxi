"""End-to-end monthly pipeline: fetch -> parse -> join -> validate -> curate.

Writes the frozen v1 contract datasets as Parquet under data/curated/<YYYY-MM>/.
"""

from __future__ import annotations

import hashlib
import importlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from fundface.contract import ContractValidationError, BENCHMARK, validate_dataset
from fundface.contract.schemas import SCHEMAS
from fundface.eda.joins import normalize_name
from fundface.pipeline import aliases as alias_mod
from fundface.pipeline import amfi, fetchers
from fundface.pipeline import stocks as stock_mod
from fundface.pipeline import universe as universe_mod
from fundface.pipeline import validation
from fundface.pipeline.config import (
    CONTRACT_VERSION, CURATED, DEFAULT_MONTH, DISCLOSURE_PAGES, PIPELINE_VERSION,
    RAW, TARGET_AMCS, WATCHLIST_HOLDINGS_AMCS, WATCHLIST_MANUAL_STEPS,
)
from fundface.pipeline.io import Fetcher, month_end, write_csv, write_parquet

MONTH_DATASETS = ("fund_master", "plan_isins", "holdings", "ter", "nav_history", "aliases")


def _fingerprint(month: str, amc_filter: str | None) -> str:
    h = hashlib.sha256()
    h.update(f"{CONTRACT_VERSION}|{PIPELINE_VERSION}|{month}|{amc_filter}".encode())
    for path in sorted(RAW.glob("*")):
        if path.is_file() and not path.name.endswith(".etag.json"):
            h.update(path.name.encode())
            h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()[:16]


def _raw_files(amc_key: str, month: str) -> list[Path]:
    out: list[Path] = []
    for p in RAW.iterdir():
        if p.is_file() and amc_key.lower() in p.name.lower() and month in p.name:
            if p.suffix.lower() in {".xls", ".xlsx", ".zip", ".xlsb"}:
                out.append(p)
    return sorted(out)


def _discover_and_fetch(month: str, amc_keys: list[str], fetcher: Fetcher, *,
                        verbose: bool = True) -> tuple[dict[str, list[Path]], list[str], dict[str, Any]]:
    files: dict[str, list[Path]] = {}
    manual: list[str] = []
    stats: dict[str, Any] = {}
    page_fetcher = Fetcher(timeout=30, max_retries=1)
    for key in amc_keys:
        cached = _raw_files(key, month)
        if verbose:
            print(f"  {key}: {len(cached)} cached disclosure file(s)", flush=True)
        if cached and key != "HDFC":
            files[key] = cached
            stats[key] = {"discovered": 0, "cached": len(cached)}
            continue
        try:
            links = fetchers.discover_links(key, month, page_fetcher)
        except Exception as exc:  # noqa: BLE001 - blocked site: report, never evade
            files[key] = cached
            stats[key] = {"discovered": 0, "cached": len(cached), "error": str(exc)}
            manual.append(
                f"[{key}] cannot scrape {DISCLOSURE_PAGES[key]} ({exc}). Fetch the "
                f"{month} disclosure manually into data/raw/"
            )
            continue
        if key == "HDFC":
            new, m, st = fetchers.download_links(key, links, fetcher, month)
            files[key] = cached + new
            manual.extend(m)
            stats[key] = st
        else:
            stats[key] = {"discovered": len(links)}
            if links and not cached:
                new, m, st = fetchers.download_links(key, links[:1], fetcher, month)
                files[key] = new
                manual.extend(m)
            else:
                files[key] = cached
                if not cached and links:
                    manual.append(f"[{key}] download manually: {links[0].url}")
        if not files.get(key):
            if key in WATCHLIST_MANUAL_STEPS:
                detail = WATCHLIST_MANUAL_STEPS[key]
            else:
                detail = (
                    f"download the {month} portfolio disclosure from "
                    f"{DISCLOSURE_PAGES[key]} and save it under data/raw/ with "
                    f"'{key}' and '{month}' in the filename"
                )
            manual.append(f"[{key}] no cached {month} disclosure. {detail}")
    return files, manual, stats


def _parse_files(amc_key: str, paths: list[Path]) -> tuple[list[pd.DataFrame], dict[str, Any]]:
    try:
        parse = importlib.import_module(f"fundface.parsers.{amc_key.lower()}").parse
    except (ImportError, AttributeError) as exc:
        return [], {"error": f"no parser for {amc_key}: {exc}"}
    frames: list[pd.DataFrame] = []
    notes: list[str] = []
    seen_hashes: set[str] = set()
    skipped = 0
    for path in paths:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen_hashes:
            skipped += 1
            continue
        seen_hashes.add(digest)
        try:
            df = parse(path)
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the run
            notes.append(f"{path.name}: {type(exc).__name__}: {exc}")
            continue
        if df is not None and not df.empty:
            frames.append(df)
    return frames, {"files": len(paths), "parsed": len(frames),
                    "duplicate_files_skipped": skipped, "notes": notes}


def dedupe_holdings(holdings: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Two disclosures for one portfolio must not double-count the same stock.

    The hash-level dedupe in `_parse_files` catches identical downloads; this
    catches different files that resolve to the same (scheme_id, stock_isin).
    """
    dupes = int(holdings.duplicated(["scheme_id", "stock_isin"]).sum())
    return holdings.drop_duplicates(["scheme_id", "stock_isin"], keep="first"), dupes


def _ter_rows(raw: pd.DataFrame, candidates: pd.DataFrame, month: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Map TER's NSDL-code file to portfolios by scheme name."""
    lookup: dict[str, str] = {}
    for r in candidates.itertuples(index=False):
        lookup.setdefault(normalize_name(str(r.scheme_name)), str(r.scheme_id))
    # Committed aliases bridge NAVAll names to TER/disclosure names (e.g. SBI
    # "Yield Fund" vs AMFI TER "Dividend Yield Fund").
    alias_ids = {
        alias_mod.compact(str(r.scheme_key)): str(r.scheme_id)
        for r in alias_mod.load_committed().itertuples(index=False)
    }
    # The benchmark is a NAV reference, not a disclosure-backed portfolio, so it
    # is not in `candidates`. Its TER is still published by AMFI; emit it under
    # the canonical benchmark id as an additive row (contract change 1.0.1).
    benchmark_key = normalize_name("HDFC Nifty 50 Index Fund")
    rows: list[dict[str, Any]] = []
    matched = 0
    for r in raw.itertuples(index=False):
        key = normalize_name(str(r.scheme_name))
        sid = lookup.get(key) or alias_ids.get(alias_mod.compact(str(r.scheme_name)))
        if not sid and key != benchmark_key:
            continue
        if sid:
            matched += 1
        values = {
            "month": month, "plan": str(r.plan).lower(),
            "base_ter_pct": r.ber, "brokerage_pct": r.brokerage,
            "transaction_cost_pct": r.transaction_cost,
            "statutory_levies_pct": r.statutory_levies,
            "total_ter_pct": r.total_ter,
        }
        if sid:
            rows.append({**values, "scheme_id": sid})
        if key == benchmark_key:
            rows.append({**values, "scheme_id": BENCHMARK["scheme_id"]})
    df = pd.DataFrame(rows, columns=list(SCHEMAS["ter"].model.model_fields))
    if not df.empty:
        df = df[df["total_ter_pct"].notna() & (df["total_ter_pct"] >= 0)]
        df = df.drop_duplicates(["month", "scheme_id", "plan"], keep="last").reset_index(drop=True)
    schemes = set(df["scheme_id"]) if not df.empty else set()
    return df, {"source_rows": len(raw), "mapped_rows": len(df),
                "matched_schemes": len(schemes),
                "universe_coverage_pct": round(100 * len(schemes) / max(len(candidates), 1), 1)}


def _fund_master(candidates: pd.DataFrame, holdings: pd.DataFrame, *, month: str
                 ) -> tuple[pd.DataFrame, dict[str, Any]]:
    sums = holdings.groupby("scheme_id")["weight_pct"].sum().to_dict() if not holdings.empty else {}
    df = candidates.copy()
    df["equity_weight_sum_pct"] = df["scheme_id"].map(sums).fillna(0.0).clip(upper=100.0)
    df["residual_pct"] = 100.0 - df["equity_weight_sum_pct"]
    df["aum_asof"] = pd.to_datetime(df["aum_asof"])
    df["is_benchmark"] = False
    bench = {
        "scheme_id": BENCHMARK["scheme_id"], "amc": "HDFC",
        "scheme_name": BENCHMARK["name"], "category": "Index Fund",
        "subcategory": "Other Scheme - Index Funds", "is_equity": True,
        "aum_cr": None, "aum_asof": pd.NaT,
        "equity_weight_sum_pct": 0.0, "residual_pct": 100.0,
        "is_benchmark": True, "amfi_code": BENCHMARK["amfi_code"],
        "nav_isin": "", "disclosure_hint": "hdfc nifty 50 index fund",
    }
    df = pd.concat([df, pd.DataFrame([bench])], ignore_index=True)
    cols = list(SCHEMAS["fund_master"].model.model_fields)
    return df[cols].reset_index(drop=True), {"benchmark_scheme_id": BENCHMARK["scheme_id"]}


def _nav_plans(plans: pd.DataFrame, candidates: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """One primary AMFI code per portfolio -> NAV metadata for the history fetch."""
    out: dict[str, dict[str, Any]] = {}
    plan_index: dict[tuple[str, str], tuple[str, str]] = {}
    for r in plans.itertuples(index=False):
        if r.key_type == "growth_isin":
            plan_index[(str(r.scheme_id), str(r.amfi_code))] = (str(r.plan), str(r.option))
    for r in candidates.itertuples(index=False):
        code = str(r.amfi_code)
        if not code or code in out:
            continue
        plan, option = plan_index.get((str(r.scheme_id), code), ("unknown", "unknown"))
        out[code] = {"scheme_id": str(r.scheme_id), "plan": plan,
                     "option": option, "is_benchmark": False}
    out[BENCHMARK["amfi_code"]] = {
        "scheme_id": BENCHMARK["scheme_id"], "plan": "direct",
        "option": "growth", "is_benchmark": True,
    }
    return out


def run_month(month: str = DEFAULT_MONTH, *, amc: str | None = None,
              resume: bool = False, verbose: bool = True) -> dict[str, Any]:
    out = CURATED / month
    out.mkdir(parents=True, exist_ok=True)
    fingerprint = _fingerprint(month, amc)
    manifest_path = out / "manifest.json"
    if manifest_path.exists() and not resume:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("fingerprint") == fingerprint and all(
            (out / f"{name}.parquet").exists() for name in MONTH_DATASETS
        ):
            if verbose:
                print(f"{month}: already curated (fingerprint {fingerprint}); nothing to do")
            return manifest
    run_id = f"{month}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{fingerprint[:6]}"
    log: dict[str, Any] = {"run_id": run_id, "month": month}
    fetcher = Fetcher()

    if verbose:
        print(f"run {run_id}: fetching AMFI inputs", flush=True)
    nav_path = RAW / "NAVAll.txt"
    if not nav_path.exists():
        fetcher.download("https://portal.amfiindia.com/spages/NAVAll.txt", "NAVAll.txt",
                         source="AMFI NAVAll", notes="scheme/ISIN mapping")
    aum, aum_meta = amfi.fetch_aum(month)
    candidates, plans, uni_stats = universe_mod.build_universe(aum, aum_meta)
    log["universe"] = uni_stats
    if verbose:
        print(f"  selected {len(candidates)} schemes; AMC order {uni_stats['amc_counts']}", flush=True)

    amc_keys = [
        k for k in candidates["amc"].value_counts().index
        if k in TARGET_AMCS or k in WATCHLIST_HOLDINGS_AMCS
    ]
    if amc:
        amc_keys = [k.upper() for k in amc.split(",") if k.upper() in amc_keys]
    files, manual, discovery_stats = _discover_and_fetch(month, amc_keys, fetcher, verbose=verbose)
    log["discovery"] = discovery_stats

    parsed_frames: list[pd.DataFrame] = []
    parse_notes: dict[str, Any] = {}
    discovery: list[dict[str, Any]] = []
    for key in amc_keys:
        frames, notes = _parse_files(key, files.get(key, []))
        parse_notes[key] = notes
        for df in frames:
            parsed_frames.append(df)
            for (skey, sname) in df[["scheme_key", "scheme_name"]].drop_duplicates().itertuples(index=False):
                discovery.append({"amc_key": key, "scheme_key": str(skey), "scheme_name": str(sname)})
    if verbose:
        print(f"  parsed {len(parsed_frames)} disclosure file(s)", flush=True)
    if not parsed_frames:
        raise RuntimeError("no holdings parsed; refusing to write an empty curated month")
    holdings = pd.concat(parsed_frames, ignore_index=True)
    aliases, unmatched, mapping = alias_mod.resolve_aliases(discovery, candidates)
    holdings["scheme_id"] = [mapping.get((str(a).upper(), str(k)), "")
                             for a, k in zip(holdings["amc"], holdings["scheme_key"])]
    holdings = holdings[holdings["scheme_id"].isin(set(candidates["scheme_id"]))].copy()
    # Two disclosures for one portfolio (e.g. a legacy copy and a discovered copy)
    # must not be summed: keep the first row for each (scheme, stock) pair.
    holdings, cross_file_dupes = dedupe_holdings(holdings)
    log["cross_file_duplicate_rows_dropped"] = cross_file_dupes
    holdings["month"] = month
    holdings["as_of_month"] = month
    log["alias"] = alias_mod.match_rate(aliases, unmatched)
    log["parse"] = parse_notes

    stocks, stock_names, stock_stats = stock_mod.canonicalize_stocks(holdings)
    canon = dict(zip(stocks["isin"], stocks["canonical_name"]))
    holdings["canonical_name"] = holdings["stock_isin"].map(canon).fillna(holdings["canonical_name"])
    log["stocks"] = stock_stats

    prepared, dupes = validation.prepare_holdings(holdings, month=month)
    log["aggregated_duplicate_isins"] = dupes

    ter_raw = amfi.parse_ter(amfi.fetch_ter(month), month)
    ter, ter_stats = _ter_rows(ter_raw, candidates, month)
    log["ter"] = ter_stats

    nav_plans = _nav_plans(plans, candidates)
    if verbose:
        print(f"  fetching NAV history for {len(nav_plans)} codes", flush=True)
    nav_hist, nav_missing = amfi.fetch_nav_history(
        nav_plans, from_date=f"{int(month[:4]) - 2}-{month[5:]}-01", to_date=month_end(month)
    )
    log["nav"] = {"rows": len(nav_hist), "codes": nav_hist["amfi_code"].nunique(),
                  "fetch_errors": len(nav_missing)}

    previous: pd.DataFrame | None = None
    y, m = int(month[:4]), int(month[5:])
    pm = f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"
    prev_dir = CURATED / pm
    if (prev_dir / "holdings.parquet").exists():
        previous = pd.read_parquet(prev_dir / "holdings.parquet")
    fund_master, master_stats = _fund_master(candidates, prepared, month=month)
    clean, report = validation.validate_run(
        month=month, holdings=prepared, previous=previous, fund_master=fund_master,
        ter_codes=set(ter["scheme_id"].astype(str)), nav_ids=set(nav_hist["scheme_id"].astype(str)),
        run_id=run_id, nav_history=nav_hist,
    )
    log["quality"] = report["totals"]
    # Scheme-level hard failures were already replaced with the previous month's
    # rows inside validate_run. Run-level hard failures have no such remedy, so
    # refuse to publish a curated month that failed one of them.
    run_hard = [
        c for c in report["checks"]
        if c.get("scope") == "run" and c.get("status") == "fail"
        and c.get("level") != "hard_unless_aggregated"
    ]
    if run_hard:
        names = ", ".join(sorted({c["check"] for c in run_hard}))
        raise RuntimeError(
            f"{month}: hard validation failure(s) at run level ({names}); "
            "curated data not written"
        )
    # Recompute fund_master sums from the validated holdings.
    fund_master, _ = _fund_master(candidates, clean, month=month)

    datasets: dict[str, pd.DataFrame] = {
        "fund_master": fund_master, "plan_isins": plans, "holdings": clean,
        "ter": ter, "nav_history": nav_hist, "aliases": aliases,
    }
    for name, df in datasets.items():
        try:
            validate_dataset(name, df)
        except ContractValidationError as exc:
            raise RuntimeError(f"contract validation failed for {name}: {exc}") from exc
        write_parquet(df, out / f"{name}.parquet")
    write_csv(unmatched, out / "unmatched.csv")
    write_csv(stocks, out / "stocks.csv")
    write_csv(stock_names, out / "stock_names.csv")
    validation.write_quality_report(report, out)
    fetchers.write_manual_steps(out, manual)

    manifest = {
        "contract_version": CONTRACT_VERSION,
        "pipeline_version": PIPELINE_VERSION,
        "source_month": month,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_hashes": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(RAW.glob("*")) if p.is_file() and not p.name.endswith(".etag.json")
        },
        "row_counts": {name: len(df) for name, df in datasets.items()},
        "quality_summary": report["totals"],
        "benchmark": {"scheme_id": BENCHMARK["scheme_id"], "amfi_code": BENCHMARK["amfi_code"],
                      "name": BENCHMARK["name"]},
        "fingerprint": fingerprint,
        "run_id": run_id,
        "log": log,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    if verbose:
        print(f"{month}: {len(fund_master)} schemes, {len(clean)} holdings rows, "
              f"{report['totals']['hard_fail']} hard failures, {report['totals']['warn']} warnings")
    return manifest
