// Mirrors `fees.py`: fee drag (the FEE input).
// Total TER of the held plan is used, never base TER. The benchmark TER is
// optional analytics only -- FEE is scored from the absolute value-weighted
// TER. Projections assume 0% gross return and no further flows.

import { totalValue, mappedSchemes, type Portfolio } from "./models";
import { pyStr } from "./pycompat";
import type { ReferenceData } from "./reference";

export interface FeeRow {
  scheme_id: string;
  // Nullable to mirror the Python model; `analyze.ts` maps to the UI shape.
  plan: string | null;
  value: number;
  ter: number | null;
  annual_cost_inr: number;
}

export interface FeeResult {
  rows: FeeRow[];
  total_value: number;
  weighted_ter: number | null;
  annual_cost_inr: number;
  benchmark_ter: number | null;
  excess_ter: number | null;
  excess_cost_inr: number | null;
  projection: Record<string, number>;
  notes: string[];
}

export function feeDrag(
  portfolio: Portfolio,
  reference: ReferenceData,
  horizons: readonly number[] = [10, 20],
): FeeResult {
  const notes: string[] = [];
  const rows: FeeRow[] = [];
  const value = totalValue(portfolio);
  let costTotal = 0.0;
  let pricedValue = 0.0;

  for (const scheme of mappedSchemes(portfolio)) {
    const ter = reference.total_ter(scheme.scheme_id, scheme.plan || "");
    if (ter === null) {
      notes.push(
        `No Total TER for ${scheme.scheme_id} / ${pyStr(scheme.plan)}; ` +
        "row excluded from averages.",
      );
    }
    const annual = scheme.value * (ter ?? 0.0);
    costTotal += annual;
    if (ter !== null) pricedValue += scheme.value;
    rows.push({
      scheme_id: scheme.scheme_id,
      plan: scheme.plan ?? null,
      value: scheme.value,
      ter,
      annual_cost_inr: annual,
    });
  }

  const weightedTer = pricedValue > 0 ? costTotal / pricedValue : null;
  const benchmarkTer = reference.benchmark_ter();
  const excessTer = weightedTer !== null && benchmarkTer !== null
    ? weightedTer - benchmarkTer
    : null;
  const excessCost = excessTer !== null ? excessTer * value : null;
  if (benchmarkTer === null) {
    notes.push(
      "This provider has no benchmark Total TER, so the rupee difference " +
      "vs benchmark is not reported. The FEE stat is scored from the " +
      "absolute value-weighted TER instead.",
    );
  }

  const projection: Record<string, number> = {};
  if (weightedTer !== null) {
    for (const years of horizons) {
      projection[`${years}y_cost_no_return`] = value * (1.0 - (1.0 - weightedTer) ** years);
    }
  }
  if (benchmarkTer !== null) {
    for (const years of horizons) {
      projection[`${years}y_benchmark_cost_no_return`] = value * (1.0 - (1.0 - benchmarkTer) ** years);
    }
  }

  if (value <= 0) notes.push("Zero portfolio value: fee drag is reported as zero.");
  return {
    rows,
    total_value: value,
    weighted_ter: weightedTer,
    annual_cost_inr: costTotal,
    benchmark_ter: benchmarkTer,
    excess_ter: excessTer,
    excess_cost_inr: excessCost,
    projection,
    notes,
  };
}
