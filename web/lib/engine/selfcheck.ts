// Dependency-free self-check. Compile with tsc, then call `runSelfCheck()`
// from any TS runtime; it returns a list of failure messages (empty = pass).
// It is intentionally NOT exported from index.ts (no import side effects).

import { analyze } from "./analyze";
import { createContractReference, percentToFraction, titleCase } from "./adapter";
import { daysBetween } from "./dates";
import { pyRound } from "./pycompat";
import type { Portfolio } from "./models";
import type { ReferenceData } from "./reference";
import { withTerminalValue, xirr } from "./xirr";

const EMPTY_REFERENCE: ReferenceData = {
  plan_isins: () => [],
  holdings: () => [],
  latest_nav: () => ({}),
  nav_history: () => [],
  total_ter: () => null,
  benchmark_nav_history: () => [],
  benchmark_ter: () => null,
  benchmark_scheme_id: () => null,
};

export function runSelfCheck(): string[] {
  const failures: string[] = [];
  const check = (ok: boolean, label: string): void => {
    if (!ok) failures.push(label);
  };
  const near = (a: number | null, b: number, tol = 1e-8): boolean =>
    a !== null && Math.abs(a - b) <= tol;

  const oneYear = xirr([["2025-01-01", -1000.0], ["2026-01-01", 1100.0]]);
  check(near(oneYear.rate, 0.10), `xirr golden 10%: ${String(oneYear.rate)}`);
  check(near(oneYear.npv_at_rate, 0.0, 1e-6), "xirr golden NPV");
  check(
    (xirr([["2025-01-01", -1000.0], ["2026-01-01", -500.0]]).reason ?? "").includes("sign"),
    "xirr all-negative must report a sign-change reason",
  );
  const sameDay = xirr([["2025-01-01", -1000.0], ["2025-01-01", 1000.0]]);
  check(sameDay.rate === 0.0, "xirr same-day zero net is 0");
  check(
    withTerminalValue([["2025-01-01", -100.0]], "2026-01-01", 110.0)[1][1] === 110.0,
    "withTerminalValue appends the terminal flow",
  );

  check(near(percentToFraction(2.15), 0.0215), "percentToFraction");
  check(titleCase("direct") === "Direct", "titleCase");
  check(pyRound(2.5) === 2 && pyRound(3.5) === 4, "pyRound ties-to-even");
  check(daysBetween("2025-01-01", "2026-01-01") === 365, "daysBetween");

  const bundle = createContractReference({
    fund_master: [{
      scheme_id: "A", amc: "X", scheme_name: "Fund A", category: "Large Cap",
      is_benchmark: false,
    }],
    plan_isins: [{
      mapping_id: "1", scheme_id: "A", amfi_code: "1", isin: "INF001A01",
      plan: "direct", option: "growth",
    }],
    holdings: [{
      month: "2026-10", scheme_id: "A", stock_isin: "INE001A0100",
      canonical_name: "Stock 01", industry: "Financials", weight_pct: 2.5,
      is_foreign: false,
    }],
    nav_history: [{
      date: "2026-11-22", amfi_code: "1", scheme_id: "A", nav: 100.0,
      plan: "direct", option: "growth", is_benchmark: false,
    }],
    ter: [{
      month: "2026-10", scheme_id: "A", plan: "direct", total_ter_pct: 1.25,
    }],
    aliases: [],
  });
  check(near(bundle.holdings("A")[0].weight, 0.025), "contract holding weight -> fraction");
  check(near(bundle.total_ter("A", "Direct"), 0.0125), "contract TER -> fraction");
  check(bundle.plan_isins()[0].plan === "Direct", "contract enum -> title case");

  const empty: Portfolio = {
    schemes: [{
      scheme_id: "A", scheme_name: "Fund A", is_index: false,
      transactions: [], closing_units: 0.0, nav: null, value: 0.0,
    }],
    unmapped_schemes: [{
      scheme_name: "Ghost", isin: null,
      reason: "No matching ISIN or alias in plan_isins.",
    }],
    valuation_date: "2026-11-22",
    source: "manual",
    warnings: [],
  };
  const result = analyze(empty, EMPTY_REFERENCE);
  check(result.archetype === "No Open Holdings", "zero value archetype");
  check(Object.values(result.stats).every((v) => v === null), "zero value stats are null");
  check(result.unmapped_schemes.length === 1, "unmapped schemes are reported");
  check(result.overall === 0 && result.tier === "bronze", "zero value rating");
  check(
    result.warnings.includes("Portfolio value is zero: card stats are not meaningful."),
    "zero value warning string",
  );
  check(
    result.data_needs.includes("No current holdings: add an open position to compute card stats."),
    "zero value data need string",
  );

  return failures;
}
