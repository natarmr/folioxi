// Mirrors `discipline.py`: SIP discipline (the DSC input).
// continuity = distinct active months / months from first SIP to valuation date;
// regularity = clamp(1 - (population stddev / mean) / 0.5, 0, 1) over the
// day-gaps between consecutive SIPs of the same scheme.

import { daysBetween, maxDate, minDate, monthIndex } from "./dates";
import type { Portfolio } from "./models";

export interface DisciplineResult {
  sip_count: number;
  active_months: number;
  span_months: number;
  continuity: number;
  regularity: number;
  notes: string[];
}

/** Population standard deviation (`statistics.pstdev`). */
function pstdev(values: readonly number[]): number {
  if (!values.length) return 0.0;
  const mean = values.reduce((s, x) => s + x, 0.0) / values.length;
  const variance = values.reduce((s, x) => s + (x - mean) ** 2, 0.0) / values.length;
  return Math.sqrt(variance);
}

export function sipDiscipline(portfolio: Portfolio): DisciplineResult {
  const notes: string[] = [];
  const byScheme = new Map<string, string[]>();
  const allDates: string[] = [];
  for (const scheme of portfolio.schemes) {
    for (const txn of scheme.transactions) {
      if (txn.kind !== "sip") continue;
      const key = scheme.scheme_id || scheme.scheme_name;
      const dates = byScheme.get(key);
      if (dates) dates.push(txn.date);
      else byScheme.set(key, [txn.date]);
      allDates.push(txn.date);
    }
  }

  if (!allDates.length) {
    return {
      sip_count: 0, active_months: 0, span_months: 0, continuity: 0.0, regularity: 0.0,
      notes: [
        "No recurring (SIP) purchases in the parsed tape. DSC is 0, not an " +
        "estimate. Smallest data addition: an explicit is_sip flag on each " +
        "parsed transaction so auto-debits described differently are counted.",
      ],
    };
  }

  const active = new Set(allDates.map(monthIndex));
  const first = minDate(allDates)!;
  const last = maxDate(allDates)!;
  const end = portfolio.valuation_date > last ? portfolio.valuation_date : last;
  const span = monthIndex(end) - monthIndex(first) + 1;
  const continuity = span > 0 ? active.size / span : 0.0;

  const intervals: number[] = [];
  for (const dates of byScheme.values()) {
    const ordered = [...dates].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
    for (let i = 0; i < ordered.length - 1; i += 1) {
      intervals.push(daysBetween(ordered[i], ordered[i + 1]));
    }
  }
  let regularity = 0.0;
  if (intervals.length >= 2) {
    const mean = intervals.reduce((s, x) => s + x, 0.0) / intervals.length;
    if (mean > 0) {
      regularity = Math.max(0.0, Math.min(1.0, 1.0 - (pstdev(intervals) / mean) / 0.5));
    }
  } else {
    notes.push(
      "Fewer than two SIP gaps: regularity cannot be assessed and is set to 0; " +
      "smallest data addition is the full dated transaction tape.",
    );
  }

  if (continuity < 1.0) notes.push("Some calendar months in the SIP window had no purchase.");
  return {
    sip_count: allDates.length,
    active_months: active.size,
    span_months: span,
    continuity,
    regularity,
    notes,
  };
}
