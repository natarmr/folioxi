"""Export the frozen curated contract datasets to a static, same-origin JSON
bundle for the browser-only v2 card.

This is a build artifact, not a contract change: it reads the committed Parquet
datasets and writes public data only. No CAS file, password or investor datum is
read or written here.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_ROOT = ROOT / "data" / "curated"
OUT_DIR = ROOT / "web" / "public" / "reference"
DATASETS = ("fund_master", "plan_isins", "holdings", "ter", "nav_history", "aliases")
RULES_VERSION = "2026.11"  # bump when scoring decisions change; methodology page follows


def jsonable(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def export(month: str, data_root: Path) -> Path:
    month_dir = data_root / month
    manifest_path = month_dir / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"no manifest.json at {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Columnar layout: the NAV table alone has ~79k rows, so repeating every
    # column name per row wastes megabytes. The browser expands this into the
    # plain row objects the contract adapter expects.
    datasets: dict[str, dict[str, Any]] = {}
    counts: dict[str, int] = {}
    nav_asof: str | None = None
    for name in DATASETS:
        path = month_dir / f"{name}.parquet"
        if not path.exists():
            raise SystemExit(f"missing {name}.parquet in {month_dir}")
        frame = pd.read_parquet(path)
        rows = [
            {key: jsonable(value) for key, value in row.items()}
            for row in frame.to_dict(orient="records")
        ]
        if name == "nav_history" and "date" in frame.columns and len(frame):
            nav_asof = str(jsonable(frame["date"].max()))
        columns = list(frame.columns)
        datasets[name] = {
            "columns": columns,
            "rows": [[row.get(column) for column in columns] for row in rows],
        }
        counts[name] = len(rows)

    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    bundle = {
        "month": month,
        "contract_version": manifest.get("contract_version", "1.0"),
        "rules_version": RULES_VERSION,
        "nav_asof": nav_asof,
        "generated_at": generated_at,
        "benchmark": manifest.get("benchmark"),
        "source_month": manifest.get("source_month"),
        "row_counts": counts,
        "datasets": datasets,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    latest = OUT_DIR / "latest.json"
    latest.write_text(
        json.dumps(bundle, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    index = {
        "latest": "latest.json",
        "months": [month],
        "row_counts": counts,
        "bytes": latest.stat().st_size,
        "source_month": manifest.get("source_month", month),
        "nav_asof": nav_asof,
        "contract_version": manifest.get("contract_version", "1.0"),
        "rules_version": RULES_VERSION,
        "generated_at": generated_at,
    }
    (OUT_DIR / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    return latest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--month", default=os.environ.get("DEFAULT_MONTH", "2026-10"))
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    args = parser.parse_args()
    path = export(args.month, args.data_root.resolve())
    counts = json.loads((OUT_DIR / "index.json").read_text(encoding="utf-8"))["row_counts"]
    print(f"wrote {path} ({path.stat().st_size:,} bytes, {counts})")


if __name__ == "__main__":
    main()
