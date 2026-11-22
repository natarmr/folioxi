"""One-off builder for the committed contract fixtures.

Reads already-parsed EDA outputs (data/interim) plus NAVAll/TER raw inputs. Does NOT
re-run the EDA. Writes tests/fixtures/curated/2026-10/*.parquet and manifest.json.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pandas as pd
from amfipy import AMFIClient

from fundface.eda.joins import normalize_name
from fundface.eda.nav import parse_navall
from fundface.eda.workbooks import load_sheet_rows

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
INTERIM = ROOT / "data/interim"
OUT = ROOT / "tests/fixtures/curated/2026-10"
MONTH = "2026-10"
BENCH_CODE = "119063"
BENCH_ID = "BENCH_NIFTY50_HDFC_DG"
CONTRACT_VERSION = "1.0"
PIPELINE_VERSION = "0.1.0"

SELECTION = {
    "PPFCF": "PPFAS",
    "HDFCEQ": "HDFC",
    "HDFCSMALLF": "HDFC",
    "HDFCMULCAP": "HDFC",
    "HDFCT2": "HDFC",
    "MIDCAP": "HDFC",
    "GF": "NIPPON",
    "EO": "NIPPON",
    "GS": "NIPPON",
    "SMEEF": "SBI",
    "SLMF": "SBI",
    "SCF": "SBI",
    "ICICI Prudential Flexi Cap Fund": "ICICI",
    "ICICI Prudential Value Fund": "ICICI",
    "ICICI Prudential Small Cap Fund": "ICICI",
}

CATEGORY_RULES = [
    ("flexi cap", "Flexi Cap Fund"),
    ("small cap", "Small Cap Fund"),
    ("large & mid", "Large & Mid Cap Fund"),
    ("large and mid", "Large & Mid Cap Fund"),
    ("multi cap", "Multi Cap Fund"),
    ("mid cap", "Mid Cap Fund"),
    ("large cap", "Large Cap Fund"),
    ("elss", "ELSS"),
    ("index", "Index Fund"),
]


def clean(s: object) -> str:
    t = re.sub(r"\s+", " ", str(s or "")).strip()
    t = t.replace("\ufffd", "").replace("$$", "").replace("**", "").strip()
    return t


def plan_of(raw: str) -> str:
    r = (raw or "").lower()
    return "direct" if "direct" in r else ("regular" if "regular" in r else "unknown")


def option_of(raw: str) -> str:
    r = (raw or "").lower()
    if "growth" in r:
        return "growth"
    if "idcw" in r or "dividend" in r:
        return "idcw"
    return "other" if r else "unknown"


def instrument_type(isin: str, section: str) -> str:
    if not isin.startswith("INE"):
        return "foreign"
    if re.search(r"reit|invit", section, re.I):
        return "reit_invit"
    return "equity"


def category_for(name: str, nav: pd.DataFrame, nav_by_name: dict[str, str]) -> tuple[str, str]:
    raw_cat = ""
    key = nav_by_name.get(name)
    if key:
        sub = nav[nav["scheme_name"] == key]
        if len(sub):
            raw_cat = str(sub.iloc[0]["category"])
    for needle, cat in CATEGORY_RULES:
        if needle in name.lower():
            return cat, raw_cat
    return "Equity Scheme - Other", raw_cat


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    holdings_all = pd.read_csv(INTERIM / "holdings_all.csv", dtype={"isin": str})
    join_refined = pd.read_csv(INTERIM / "join_refined.csv")
    nav = parse_navall(RAW / "NAVAll.txt")

    # nav_name -> canonical disclosure name (from the AMC-aware EDA join)
    nav_by_name = dict(zip(join_refined["nav_name"], join_refined["best"]))
    # scheme_name -> scheme_id
    name_to_id = dict(zip(holdings_all["scheme_name"], holdings_all["scheme_id"]))

    # ---------------- fund_master ----------------
    fm_rows = []
    for sid, amc in SELECTION.items():
        sub = holdings_all[holdings_all["scheme_id"] == sid]
        if sub.empty:
            raise SystemExit(f"missing holdings for {sid}")
        name = sub["scheme_name"].iloc[0]
        cat, subcat = category_for(name, nav, nav_by_name)
        wsum = float(sub["weight"].sum() * 100)
        fm_rows.append(
            {
                "scheme_id": sid,
                "amc": amc,
                "scheme_name": clean(name),
                "category": cat,
                "subcategory": subcat or None,
                "is_equity": True,
                "aum_cr": None,
                "aum_asof": None,
                "equity_weight_sum_pct": round(wsum, 4),
                "residual_pct": round(100 - wsum, 4),
                "is_benchmark": False,
            }
        )
    bench = nav[nav["scheme_code"] == BENCH_CODE].iloc[0]
    fm_rows.append(
        {
            "scheme_id": BENCH_ID,
            "amc": "HDFC",
            "scheme_name": clean(bench["scheme_name"]),
            "category": "Index Fund",
            "subcategory": "Nifty 50 Index Fund",
            "is_equity": True,
            "aum_cr": None,
            "aum_asof": None,
            "equity_weight_sum_pct": 0.0,
            "residual_pct": 0.0,
            "is_benchmark": True,
        }
    )
    fund_master = pd.DataFrame(fm_rows)

    # ---------------- plan_isins ----------------
    nav_to_sid = {}
    for nav_name, best in zip(join_refined["nav_name"], join_refined["best"]):
        sid = name_to_id.get(best)
        if isinstance(sid, str):
            nav_to_sid[normalize_name(clean(nav_name))] = sid

    pi_rows = []
    for sid in SELECTION:
        sub = nav[nav["scheme_name"].map(lambda s: nav_to_sid.get(normalize_name(clean(s))) == sid)]
        if sub.empty:
            raise SystemExit(f"no NAV rows for {sid}")
        for r in sub.itertuples(index=False):
            for isin, kt in [(r.isin_growth, "growth_isin"), (r.isin_reinvest, "reinvestment_isin")]:
                if isinstance(isin, str) and re.match(r"^INF[A-Z0-9]{9}$", isin.strip()):
                    pi_rows.append(
                        {
                            "mapping_id": f"{r.scheme_code}|{isin.strip()}",
                            "scheme_id": sid,
                            "amfi_code": str(r.scheme_code),
                            "isin": isin.strip(),
                            "key_type": kt,
                            "plan": plan_of(r.plan),
                            "option": option_of(r.option),
                        }
                    )
            if not any(isinstance(x, str) and x.startswith("INF") for x in (r.isin_growth, r.isin_reinvest)):
                pi_rows.append(
                    {
                        "mapping_id": f"{r.scheme_code}|NA",
                        "scheme_id": sid,
                        "amfi_code": str(r.scheme_code),
                        "isin": None,
                        "key_type": "amfi_code_only",
                        "plan": plan_of(r.plan),
                        "option": option_of(r.option),
                    }
                )
    b = nav[nav["scheme_code"] == BENCH_CODE].iloc[0]
    pi_rows.append(
        {
            "mapping_id": f"{BENCH_CODE}|{b.isin_growth}",
            "scheme_id": BENCH_ID,
            "amfi_code": BENCH_CODE,
            "isin": b.isin_growth,
            "key_type": "growth_isin",
            "plan": plan_of(b.plan),
            "option": option_of(b.option),
        }
    )
    plan_isins = pd.DataFrame(pi_rows).drop_duplicates("mapping_id")

    # ---------------- holdings ----------------
    h = holdings_all[holdings_all["scheme_id"].isin(SELECTION)].copy()
    h["month"] = MONTH
    h["weight_pct"] = h["weight"] * 100
    h["raw_name"] = h["name"].map(lambda x: str(x or "").strip())
    h["canonical_name"] = h["raw_name"].map(clean)
    h["isin"] = h["isin"].astype(str).str.strip().str.upper()
    h["instrument_type"] = [
        instrument_type(i, s) for i, s in zip(h["isin"], h["section"].fillna(""))
    ]
    h["is_foreign"] = ~h["isin"].str.startswith("INE")
    h["quantity"] = pd.to_numeric(h["quantity"], errors="coerce")
    h["market_value_lakhs"] = pd.to_numeric(h["market_value_lakhs"], errors="coerce")
    h["source_row"] = pd.to_numeric(h["source_row"], errors="coerce").astype("Int64")
    holdings = h[
        [
            "month",
            "scheme_id",
            "isin",
            "raw_name",
            "canonical_name",
            "industry",
            "weight_pct",
            "quantity",
            "market_value_lakhs",
            "instrument_type",
            "is_foreign",
            "source_row",
        ]
    ].rename(columns={"isin": "stock_isin"})
    holdings["month"] = MONTH
    holdings["industry"] = holdings["industry"].map(lambda x: clean(x) or None)
    holdings = holdings[(holdings["weight_pct"] > 0) & (holdings["stock_isin"].str.len() == 12)]

    # ---------------- ter ----------------
    ter_raw = load_sheet_rows(RAW / "AMFI_TER_10-2026.xlsx", "TER_Revised")
    header = [str(c or "").strip() for c in ter_raw[0]]
    ter_df = pd.DataFrame(ter_raw[1:], columns=header)
    ter_df = ter_df.drop_duplicates("NSDL Scheme Code", keep="last")

    def tc(*needles: str) -> str:
        for c in ter_df.columns:
            if all(n.lower() in c.lower() for n in needles):
                return c
        raise KeyError(needles)

    cols = {
        "base": tc("Regular Plan", "Base Expense"),
        "brokerage": tc("Regular Plan", "Brokerage"),
        "transaction": tc("Regular Plan", "Transaction Cost"),
        "statutory": tc("Regular Plan", "Statutory"),
        "total": tc("Regular Plan", "Total TER"),
        "base_d": tc("Direct Plan", "Base Expense"),
        "brokerage_d": tc("Direct Plan", "Brokerage"),
        "transaction_d": tc("Direct Plan", "Transaction Cost"),
        "statutory_d": tc("Direct Plan", "Statutory"),
        "total_d": tc("Direct Plan", "Total TER"),
    }
    ter_rows = []
    unmatched = []
    for sid in SELECTION:
        cname = fund_master.loc[fund_master["scheme_id"] == sid, "scheme_name"].iloc[0]
        nq = normalize_name(cname)
        best, score, code = None, 0.0, None
        for r in ter_df.itertuples(index=False):
            s = __import__("difflib").SequenceMatcher(None, nq, normalize_name(str(r[1]))).ratio()
            if s > score:
                best, score, code = str(r[1]), s, str(r[0])
        if score < 0.84:
            unmatched.append((sid, cname, best, round(score, 3)))
            continue
        row = ter_df[ter_df["NSDL Scheme Code"] == code]
        if row.empty:
            continue
        row = row.iloc[0]
        for plan, pfx in [("regular", ""), ("direct", "_d")]:
            ter_rows.append(
                {
                    "month": MONTH,
                    "scheme_id": sid,
                    "plan": plan,
                    "base_ter_pct": float(row[cols["base" + pfx]]),
                    "brokerage_pct": float(row[cols["brokerage" + pfx]]),
                    "transaction_cost_pct": float(row[cols["transaction" + pfx]]),
                    "statutory_levies_pct": float(row[cols["statutory" + pfx]]),
                    "total_ter_pct": float(row[cols["total" + pfx]]),
                }
            )
    ter = pd.DataFrame(ter_rows)
    print("TER unmatched:", unmatched)

    # ---------------- aliases ----------------
    alias_rows = []
    selected_names = dict(zip(fund_master["scheme_id"], fund_master["scheme_name"]))
    # High-confidence variants only: NAV names that differ from the canonical name but
    # normalise to the same portfolio (parentheticals and "erstwhile" phrases stripped).
    def without_parens(s: str) -> str:
        return re.sub(r"\(.*?\)", " ", str(s)).replace("erstwhile", " ").lower()

    for r in nav.itertuples(index=False):
        nn = normalize_name(without_parens(r.scheme_name))
        for sid, cname in selected_names.items():
            if nn == normalize_name(without_parens(cname)) and str(r.scheme_name) != cname:
                alias_rows.append(
                    {"variant_name": str(r.scheme_name), "scheme_id": sid, "match_score": 1.0, "method": "variant"}
                )
    # Two drifts verified in the EDA report that normalisation cannot resolve.
    def find_id(amc: str, needle: str) -> str | None:
        m = holdings_all[(holdings_all["amc"] == amc) & (holdings_all["scheme_name"].str.contains(needle, case=False, na=False))]
        return m["scheme_id"].iloc[0] if len(m) else None

    manual = [
        ("SBI SMALL CAP FUND", find_id("SBI", "Smallcap")),
        ("Nippon India Flexi Cap Fund", find_id("NIPPON", "Flexi Cap")),
    ]
    for variant, sid in manual:
        if sid:
            alias_rows.append({"variant_name": variant, "scheme_id": sid, "match_score": 0.95, "method": "manual"})
    aliases = pd.DataFrame(alias_rows).drop_duplicates("variant_name")

    # ---------------- nav_history ----------------
    client = AMFIClient()
    nav_rows = []
    wanted = list(SELECTION) + [BENCH_ID]
    for sid in wanted:
        pid = BENCH_CODE if sid == BENCH_ID else None
        if pid is None:
            sub = plan_isins[(plan_isins["scheme_id"] == sid) & (plan_isins["plan"] == "direct") & (plan_isins["option"] == "growth")]
            if sub.empty:
                sub = plan_isins[plan_isins["scheme_id"] == sid]
            pid = str(sub.iloc[0]["amfi_code"])
        try:
            data = client.nav.history(pid, "2026-08-01", "2026-11-22")
        except Exception as exc:
            print(f"NAV history failed for {sid}/{pid}: {type(exc).__name__}")
            time.sleep(1.0)
            continue
        for grp in data.get("nav_groups", []):
            for rec in grp.get("historical_records", []):
                try:
                    v = float(rec["nav"])
                except (TypeError, ValueError):
                    continue
                if v <= 0:
                    continue
                nav_rows.append(
                    {
                        "date": rec["date"],
                        "amfi_code": str(pid),
                        "scheme_id": None if sid == BENCH_ID else sid,
                        "nav": v,
                        "plan": plan_of(str(rec.get("Plan", ""))),
                        "option": option_of(str(rec.get("Option", ""))),
                        "is_benchmark": sid == BENCH_ID,
                    }
                )
        time.sleep(1.0)
    nav_history = pd.DataFrame(nav_rows).drop_duplicates(["date", "amfi_code"])

    # ---------------- write ----------------
    datasets = {
        "fund_master": fund_master,
        "plan_isins": plan_isins,
        "holdings": holdings,
        "ter": ter,
        "nav_history": nav_history,
        "aliases": aliases,
    }
    for name, df in datasets.items():
        if name == "fund_master":
            df = df.copy()
            df["aum_asof"] = pd.to_datetime(df["aum_asof"], errors="coerce").dt.date
        if name == "nav_history":
            df = df.copy()
            df["date"] = pd.to_datetime(df["date"]).dt.date
        df.to_parquet(OUT / f"{name}.parquet", index=False)
        print(f"{name}: {len(df)} rows")

    # ---------------- manifest ----------------
    manifest_rows = pd.read_csv(ROOT / "data/MANIFEST.csv")
    hashes = {
        Path(r["local_path"]).name: r["sha256"]
        for _, r in manifest_rows.iterrows()
    }
    quality = {
        "equity_weight_sum_min": float(holdings.groupby("scheme_id")["weight_pct"].sum().min()),
        "equity_weight_sum_max": float(holdings.groupby("scheme_id")["weight_pct"].sum().max()),
        "invalid_isins": int((~holdings["stock_isin"].str.match(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")).sum()),
        "duplicate_holding_keys": int(holdings.duplicated(["month", "scheme_id", "stock_isin"]).sum()),
        "foreign_holdings": int(holdings["is_foreign"].sum()),
        "schemes": int(fund_master["scheme_id"].nunique() - 1),
    }
    manifest = {
        "contract_version": CONTRACT_VERSION,
        "pipeline_version": PIPELINE_VERSION,
        "source_month": MONTH,
        "generated_at": datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(),
        "input_hashes": hashes,
        "row_counts": {k: len(v) for k, v in datasets.items()},
        "quality_summary": quality,
        "benchmark": {"scheme_id": BENCH_ID, "amfi_code": BENCH_CODE, "name": clean(bench["scheme_name"])},
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    total = sum(p.stat().st_size for p in OUT.iterdir())
    print(f"fixtures total: {total/1024/1024:.2f} MB -> {OUT}")
    if total > 2 * 1024 * 1024:
        raise SystemExit("fixtures exceed 2 MB")


if __name__ == "__main__":
    main()
