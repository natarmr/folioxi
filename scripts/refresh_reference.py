"""One-command reference refresh, used locally and by GitHub Actions.

It curates a month (idempotently), refuses to publish a bad month, exports the
browser bundle, and records a status line. It only ever touches public reference
data: no CAS PDF, password or investor datum is read or written here.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_web_reference import export  # noqa: E402

STATUS_FILE = ROOT / "docs" / "runtime" / "reachability.txt"


def previous_month() -> str:
    today = date.today()
    first = today.replace(day=1)
    return (first - timedelta(days=1)).strftime("%Y-%m")


def check_quality(month: str, data_root: Path) -> dict:
    path = data_root / month / "quality_report.json"
    if not path.exists():
        raise SystemExit(f"no quality report for {month}; pipeline did not produce a usable month")
    report = json.loads(path.read_text(encoding="utf-8"))
    totals = report.get("totals", {})
    hard = int(totals.get("hard_fail", 0))
    if hard:
        schemes = report.get("hard_failed_schemes", [])
        raise SystemExit(
            f"{month} has {hard} hard failures ({len(schemes)} schemes); refusing to publish"
        )
    return totals


def record_status(summary: dict) -> None:
    STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    line = (
        f"{summary['generated_at']} month={summary['month']} "
        f"nav_asof={summary['nav_asof']} hard_fail=0 "
        f"warnings={summary['warn']} bytes={summary['bytes']} "
        f"source={'schedule' if summary.get('scheduled') else 'manual'}"
    )
    with STATUS_FILE.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--month", default=None, help="YYYY-MM (default: previous month)")
    parser.add_argument("--data-root", type=Path, default=ROOT / "data" / "curated")
    parser.add_argument("--skip-pipeline", action="store_true",
                        help="export an already curated month without re-running the pipeline")
    parser.add_argument("--scheduled", action="store_true", help="mark the status line as scheduled")
    args = parser.parse_args()

    month = args.month or previous_month()
    data_root = args.data_root.resolve()

    if not args.skip_pipeline:
        subprocess.run(
            [sys.executable, "-m", "fundface.cli", "run", "--month", month],
            cwd=ROOT,
            check=True,
        )

    totals = check_quality(month, data_root)
    bundle = export(month, data_root)
    index = json.loads((bundle.parent / "index.json").read_text(encoding="utf-8"))

    summary = {
        "month": month,
        "nav_asof": index.get("nav_asof"),
        "generated_at": index.get("generated_at"),
        "hard_fail": totals.get("hard_fail", 0),
        "warn": totals.get("warn", 0),
        "passed": totals.get("passed", 0),
        "bytes": index.get("bytes"),
        "scheduled": args.scheduled,
    }
    record_status(summary)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
