// Mirrors `benchmark.py`: replay the investor's dated money into an index fund
// to get the benchmark XIRR used by RET. A redemption larger than the units
// held is allowed to go negative (documented simplification: borrow at NAV).

import type { ISODate } from "./dates";
import type { NavPoint } from "./models";
import { xirr, type CashFlow, type XirrResult } from "./xirr";

export interface BenchmarkResult {
  benchmark_xirr: XirrResult;
  terminal_value: number;
  units_tracked: number;
  notes: string[];
}

/** Python's read-only `rate` property, exposed as a pure function. */
export function benchmarkRate(result: BenchmarkResult): number | null {
  return result.benchmark_xirr.rate;
}

/** Most recent NAV on or before `day`; if none, the earliest available NAV. */
export function navOnOrBefore(history: readonly NavPoint[], day: ISODate): number | null {
  let eligible: NavPoint | null = null;
  for (const point of history) {
    if (point.date <= day && (eligible === null || point.date > eligible.date)) eligible = point;
  }
  if (eligible) return eligible.nav;
  if (history.length) {
    let earliest = history[0];
    for (const point of history) if (point.date < earliest.date) earliest = point;
    return earliest.nav;
  }
  return null;
}

export function replayBenchmark(
  flows: readonly CashFlow[],
  historyInput: readonly NavPoint[],
  terminalDate: ISODate,
): BenchmarkResult {
  const history = [...historyInput].sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  const notes: string[] = [];
  if (!history.length) {
    return {
      benchmark_xirr: {
        rate: null, npv_at_rate: null, iterations: 0, span_days: 0,
        reason: "No benchmark NAV history available.", notes: [],
      },
      terminal_value: 0.0,
      units_tracked: 0.0,
      notes: ["RET not computable: benchmark NAV history is missing."],
    };
  }
  if (history.length < 2) {
    notes.push("Only one benchmark NAV point; terminal value uses that single price.");
  }

  let units = 0.0;
  for (const [day, cf] of [...flows].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0))) {
    const nav = navOnOrBefore(history, day);
    if (nav === null || nav <= 0) {
      notes.push(`No usable benchmark NAV on ${day}; flow skipped.`);
      continue;
    }
    units += -cf / nav;
  }
  const lastNav = history[history.length - 1].nav;
  const terminal = units * lastNav;
  const benchmarkFlows: CashFlow[] = [...flows];
  if (terminal !== 0.0) benchmarkFlows.push([terminalDate, terminal]);
  return {
    benchmark_xirr: xirr(benchmarkFlows),
    terminal_value: terminal,
    units_tracked: units,
    notes,
  };
}
