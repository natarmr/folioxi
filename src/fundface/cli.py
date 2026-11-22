"""Command-line entry point: `pipeline run --month YYYY-MM [--amc X] [--resume]`."""

from __future__ import annotations

import argparse
import json
import sys

from fundface.pipeline.config import DEFAULT_MONTH
from fundface.pipeline.run import run_month


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pipeline", description="Monthly mutual-fund data pipeline")
    sub = p.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="curate one month")
    run.add_argument("--month", default=DEFAULT_MONTH, help="YYYY-MM (default: 2026-10)")
    run.add_argument("--amc", default=None,
                     help="comma-separated AMC keys to restrict the run (e.g. HDFC,SBI)")
    run.add_argument("--resume", action="store_true",
                     help="reuse cached downloads and regenerate even if the month looks complete")
    run.add_argument("--quiet", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        try:
            manifest = run_month(args.month, amc=args.amc, resume=args.resume,
                                 verbose=not args.quiet)
        except Exception as exc:  # noqa: BLE001 - CLI should fail with a clear message
            print(f"pipeline run failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        if args.quiet:
            print(json.dumps({"run_id": manifest["run_id"], "counts": manifest["row_counts"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
