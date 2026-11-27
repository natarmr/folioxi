// Mirrors `volatility.py`: portfolio volatility (the RSK input).
// Today's units are held constant and revalued on each scheme's daily NAV
// over the trailing window. This is CURRENT-BASKET, CONSTANT-WEIGHT volatility,
// not the volatility of the investor's actual historical account.

import { addDays } from "./dates";
import { totalValue, mappedSchemes, type Portfolio } from "./models";
import { formatPercent0 } from "./pycompat";
import type { ReferenceData } from "./reference";

export interface VolatilityResult {
  annualized_vol: number | null;
  daily_obs: number;
  coverage: number;
  window_days: number;
  notes: string[];
}

function pstdev(values: readonly number[]): number {
  if (!values.length) return 0.0;
  const mean = values.reduce((s, x) => s + x, 0.0) / values.length;
  const variance = values.reduce((s, x) => s + (x - mean) ** 2, 0.0) / values.length;
  return Math.sqrt(variance);
}

export function portfolioVolatility(
  portfolio: Portfolio,
  reference: ReferenceData,
  lookbackDays = 365,
): VolatilityResult {
  const end = portfolio.valuation_date;
  const start = addDays(end, -lookbackDays);
  const notes: string[] = [];
  const series = new Map<string, Map<string, number>>();
  let coveredValue = 0.0;
  const value = totalValue(portfolio);

  for (const scheme of mappedSchemes(portfolio)) {
    if (scheme.value <= 0) continue;
    const usable = new Map<string, number>();
    for (const point of reference.nav_history(scheme.scheme_id, start, end)) {
      if (point.nav > 0) usable.set(point.date, point.nav);
    }
    if (usable.size < 2) {
      notes.push(`Insufficient NAV history for ${scheme.scheme_id}; excluded from RSK.`);
      continue;
    }
    series.set(scheme.scheme_id, usable);
    coveredValue += scheme.value;
  }

  const base = (extra: string[]): VolatilityResult => ({
    annualized_vol: null,
    daily_obs: 0,
    coverage: value > 0 ? coveredValue / value : 0.0,
    window_days: lookbackDays,
    notes: [...notes, ...extra],
  });

  if (!series.size) {
    return base([
      "RSK not computable: no scheme has NAV history. Smallest data " +
      "addition: daily NAV series per scheme for the trailing 365 days.",
    ]);
  }

  let common = new Set([...series.values()][0].keys());
  for (const points of series.values()) {
    const next = new Set<string>();
    for (const d of common) if (points.has(d)) next.add(d);
    common = next;
  }
  const dates = [...common].sort();
  if (dates.length < 3) {
    return base(["Fewer than three common NAV dates; RSK not computable."]);
  }

  const schemes = mappedSchemes(portfolio);
  const values = dates.map((d) => {
    let sum = 0.0;
    for (const scheme of schemes) {
      const points = series.get(scheme.scheme_id);
      if (scheme.value > 0 && points) sum += scheme.closing_units * points.get(d)!;
    }
    return sum;
  });
  if (values.some((v) => v <= 0)) {
    return base(["Non-positive portfolio value in NAV series; RSK skipped."]);
  }

  const returns: number[] = [];
  for (let i = 1; i < values.length; i += 1) returns.push(values[i] / values[i - 1] - 1.0);
  const vol = pstdev(returns) * Math.sqrt(252);
  if (value > 0 && coveredValue < value * 0.999) {
    notes.push(
      `RSK covers ${formatPercent0(coveredValue / value)} of invested value; ` +
      "schemes without NAV history are excluded.",
    );
  }
  return {
    annualized_vol: vol,
    daily_obs: returns.length,
    coverage: value > 0 ? coveredValue / value : 0.0,
    window_days: lookbackDays,
    notes,
  };
}
