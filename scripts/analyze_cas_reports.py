"""Analyse local CAS PDFs and write Markdown reports (no styled card).

    DATA_ROOT=/path/to/data/curated uv run python scripts/analyze_cas_reports.py

Privacy: CAS files stay in cas_inbox/, are parsed in memory, and never leave the
machine. Reports contain only public identifiers (fund names, ISINs) and derived
numbers. Every report is scanned with find_pii() before it is written; if any
PAN/email/phone/folio-like pattern appears, the script refuses to write it.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fundface.engine import (  # noqa: E402
    analyze,
    find_pii,
    get_reference,
    portfolio_from_cas,
    portfolio_from_cdsl_cas,
)


def _statement(raw):
    """Return (data, is_cdsl) for both casparser statement shapes."""
    data = raw.model_dump() if hasattr(raw, "model_dump") else raw
    if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict):
        data = data["data"]
    return data, bool(isinstance(data, dict) and "accounts" in data)


def _load_passwords(env_file: Path) -> list[str]:
    """All CAS_PASSWORD* values from the environment and the local env file.

    A CDSL statement and a CAMS statement often use different passwords. Every
    candidate is tried on each file; no value is ever printed.
    """
    import os

    candidates: list[str] = []

    def add(key: str, value: str) -> None:
        if "PASSWORD" in key.upper() and value.strip():
            candidates.append(value.strip().strip('"').strip("'"))

    for key, value in os.environ.items():
        add(key, value)
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            text = line.strip()
            if text.startswith("#"):
                continue
            if "=" in text:
                key, value = text.split("=", 1)
            elif ":" in text:
                key, value = text.split(":", 1)
            else:
                continue
            add(key.strip(), value.strip())
    return list(dict.fromkeys(candidates))


def _read_cas(pdf: Path, passwords: list[str]):
    """Try each local password; never echo parser errors (they can quote CAS text)."""
    import casparser  # default backend, no extras

    for password in passwords:
        try:
            return casparser.read_cas_pdf(str(pdf), password)
        except Exception:
            continue
    return None


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.2f}%"


def _num(value: float | None) -> str:
    return "—" if value is None else f"{value:,.2f}"


def _list(items, limit: int = 5) -> str:
    values = list(items)
    if not values:
        return "—"
    return "; ".join(str(x) for x in values[:limit])


def build_report(label: str, result, portfolio, *, as_of: date) -> str:
    a = result.analytics
    s = result.stats
    stats = s.model_dump()
    lines = [
        f"# CAS analysis — {label}",
        "",
        f"- Valuation date: **{as_of.isoformat()}**",
        f"- Source: {result.source}",
    ]
    if result.source == "cdsl":
        lines += [
            "",
            "> Holdings-only CDSL/NSDL statement: no dated cash flows exist, so"
            " RET and DSC are not computed. DIV, CON, FEE and RSK are still"
            " derived from the real curated reference bundle.",
        ]
    lines += [
        "",
        f"- Mapped schemes: **{result.n_schemes}**; unmapped: **{len(result.unmapped_schemes)}**",
    ]
    total_schemes = result.n_schemes + len(result.unmapped_schemes)
    lines += [
        f"- Universe coverage: **{result.n_schemes / total_schemes:.0%}**"
        " (v1 universe = top 150 equity/index portfolios across five AMCs)",
        f"- Overall: **{result.overall}/99** — {result.tier} — **{result.archetype}**",
        "",
        "## Six card stats",
        "",
        "| Stat | Score | Meaning |",
        "|---|---:|---|",
        f"| DIV | {s.DIV if s.DIV is not None else '—'} | diversification (overlap) |",
        f"| RET | {s.RET if s.RET is not None else '—'} | XIRR excess vs the benchmark index fund |",
        f"| FEE | {s.FEE if s.FEE is not None else '—'} | absolute value-weighted Total TER |",
        f"| CON | {s.CON if s.CON is not None else '—'} | stock/sector concentration |",
        f"| DSC | {s.DSC if s.DSC is not None else '—'} | SIP continuity and regularity |",
        f"| RSK | {s.RSK if s.RSK is not None else '—'} | current-basket volatility (see note) |",
        "",
        "## Return",
        "",
        f"- Portfolio XIRR: **{_pct(a.xirr.rate)}**"
        + (f" ({a.xirr.reason})" if a.xirr.reason else ""),
        f"- Benchmark XIRR (same cash flows): **{_pct(a.benchmark.rate)}**",
        f"- Excess return: **{_pct(result.analytics.excess_return)}**",
        f"- Benchmark terminal value: ₹{_num(a.benchmark.terminal_value)}"
        f" over {len(a.benchmark.notes)} note(s)",
        "",
        "## Overlap (DIV input)",
        "",
        f"- Funds compared: {a.overlap.n_funds}",
        f"- Mean pairwise overlap: {_pct(a.overlap.mean_pairwise)};"
        f" max: {_pct(a.overlap.max_pairwise)}",
        f"- Duplicated share of stock money: {_pct(a.overlap.duplicated_share)}",
        "- Top duplicated stocks: " + _list(
            f"{x.isin} {x.name} ({_pct(x.exposure)}, {x.fund_count} funds)"
            for x in a.overlap.top_duplicated
        ),
        "",
        "## Fees (FEE input)",
        "",
        f"- Value-weighted Total TER: **{_pct(a.fees.weighted_ter)}**",
        f"- Annual cost: **₹{_num(a.fees.annual_cost_inr)}**",
        f"- Benchmark TER: {_pct(a.fees.benchmark_ter)};"
        f" excess TER: {_pct(a.fees.excess_ter)};"
        f" excess cost: ₹{_num(a.fees.excess_cost_inr)}",
        "- 10-year cost at 0% gross return: ₹"
        f"{_num(a.fees.projection.get('10y_cost_no_return'))}",
        "- 20-year cost at 0% gross return: ₹"
        f"{_num(a.fees.projection.get('20y_cost_no_return'))}",
        "",
        "## Concentration (CON input)",
        "",
        f"- Top-10 stock share: **{_pct(a.concentration.top10_share)}**",
        f"- Largest sector: "
        f"{a.concentration.sectors[0].sector if a.concentration.sectors else '—'}"
        f" ({_pct(a.concentration.sectors[0].exposure) if a.concentration.sectors else '—'})",
        f"- Foreign share: {_pct(a.concentration.foreign_share)}; HHI: {a.concentration.hhi:.4f}",
        "- Largest holdings: " + _list(
            f"{x.name} ({_pct(x.exposure)})" for x in a.concentration.top10_stocks
        ),
        "",
        "## SIP discipline (DSC input)",
        "",
        f"- Tagged SIPs: {a.discipline.sip_count};"
        f" active months {a.discipline.active_months}/{a.discipline.span_months}",
        f"- Continuity {a.discipline.continuity:.2f};"
        f" regularity {a.discipline.regularity:.2f}",
        "",
        "## Risk (RSK input)",
        "",
        f"- Annualised volatility: **{_pct(a.volatility.annualized_vol)}**"
        f" from {a.volatility.daily_obs} daily observations",
        f"- Value coverage: {_pct(a.volatility.coverage)}",
        "",
        "> RSK describes the **current basket held at constant weights** over the"
        " trailing window. It is a portfolio-health measure, **not** the volatility"
        " of the investor's actual historical account (past SIPs and switches changed"
        " units over time).",
        "",
        "## Unmapped schemes",
        "",
    ]
    if result.unmapped_schemes:
        for u in result.unmapped_schemes:
            lines.append(f"- {u.scheme_name} ({u.isin or 'no ISIN'}): {u.reason}")
    else:
        lines.append("- none — every CAS scheme joined to the curated universe")
    lines += ["", "## Warnings and data needs", ""]
    for w in result.warnings:
        lines.append(f"- {w}")
    for need in result.data_needs:
        lines.append(f"- Data need: {need}")
    if not result.warnings and not result.data_needs:
        lines.append("- none")
    lines += [
        "",
        "---",
        "",
        "Generated locally from your CAS. No investor name, PAN, email, phone or"
        " folio is stored in this report.",
        "",
    ]
    text = "\n".join(lines)
    found = find_pii(text)
    if found:
        raise RuntimeError(f"refusing to write report: PII patterns {found}")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cas-dir", default=str(ROOT / "cas_inbox"))
    parser.add_argument("--env-file", help="default: <cas-dir>/.env")
    parser.add_argument("--out-dir", help="default: <cas-dir>/reports")
    parser.add_argument("--as-of", default="2026-10-31")
    parser.add_argument("--month", default="2026-10")
    parser.add_argument("--preflight", action="store_true", help="only count parsed objects")
    parser.add_argument("--emit-json", action="store_true",
                        help="also write a PII-scanned Result JSON for the web card")
    args = parser.parse_args()

    cas_dir = Path(args.cas_dir)
    env_file = Path(args.env_file) if args.env_file else cas_dir / ".env"
    out_dir = Path(args.out_dir) if args.out_dir else cas_dir / "reports"
    passwords = _load_passwords(env_file)
    if not passwords:
        print("No CAS_PASSWORD* value found in the environment or the env file.")
        return 2
    valuation = date.fromisoformat(args.as_of)

    reference = get_reference()
    pdfs = sorted(cas_dir.glob("*.pdf"))
    if not pdfs:
        print(f"No CAS PDFs found in {cas_dir}")
        return 1

    summaries: list[tuple[str, object]] = []
    for index, pdf in enumerate(pdfs, start=1):
        cas = _read_cas(pdf, passwords)
        if cas is None:
            print(f"CAS {index}: could not parse with any configured password")
            return 2
        data, is_cdsl = _statement(cas)
        label = f"CAS {index} ({'CDSL' if is_cdsl else 'CAMS'})"
        if args.preflight:
            if is_cdsl:
                accounts = data.get("accounts", []) or []
                funds = sum(len(a.get("mutual_funds") or []) for a in accounts)
                equities = sum(len(a.get("equities") or []) for a in accounts)
                safe = (f"{label}: format=CDSL accounts={len(accounts)} "
                        f"mutual_funds={funds} equities={equities}")
            else:
                folios = data.get("folios", []) or []
                schemes = [s for f in folios for s in (f.get("schemes") or [])]
                txns = [t for s in schemes for t in (s.get("transactions") or [])]
                safe = (f"{label}: format=CAMS folios={len(folios)} "
                        f"schemes={len(schemes)} transactions={len(txns)}")
            assert find_pii(safe) == []
            print(safe)
            continue
        if is_cdsl:
            portfolio = portfolio_from_cdsl_cas(cas, reference, valuation_date=valuation)
        else:
            portfolio = portfolio_from_cas(cas, reference, valuation_date=valuation)
        del cas
        result = analyze(portfolio, reference)
        report = build_report(label, result, portfolio, as_of=valuation)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"cas_{index}_{args.month}_analysis.md"
        path.write_text(report, encoding="utf-8")
        print(f"{label}: wrote {path.name}")
        if args.emit_json:
            payload = result.model_dump_json(indent=2)
            found = find_pii(payload)
            if found:
                raise RuntimeError(f"refusing to write Result JSON: PII patterns {found}")
            json_path = out_dir / f"cas_{index}_{args.month}_result.json"
            json_path.write_text(payload, encoding="utf-8")
            print(f"{label}: wrote {json_path.name}")
        summaries.append((label, result))

    if args.preflight or not summaries:
        return 0

    lines = [
        "# CAS comparison",
        "",
        f"- Valuation date: **{valuation.isoformat()}**",
        f"- Statements analysed: {len(summaries)}",
        "",
        "| CAS | Schemes | Coverage | DIV | RET | FEE | CON | DSC | RSK | Overall | Tier | Archetype |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for label, result in summaries:
        s = result.stats
        total = result.n_schemes + len(result.unmapped_schemes)
        coverage = f"{result.n_schemes / total:.0%}" if total else "—"
        cells = [label, str(result.n_schemes), coverage] + [
            str(getattr(s, key)) if getattr(s, key) is not None else "—"
            for key in ("DIV", "RET", "FEE", "CON", "DSC", "RSK")
        ] + [str(result.overall), result.tier, result.archetype]
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "The statements may cover different periods; compare the inputs, not"
        " just the scores. See the individual reports for analytics and warnings.",
        "",
    ]
    comparison = "\n".join(lines)
    found = find_pii(comparison)
    if found:
        raise RuntimeError(f"refusing to write comparison: PII patterns {found}")
    path = out_dir / f"cas_comparison_{args.month}.md"
    path.write_text(comparison, encoding="utf-8")
    print(f"wrote {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
