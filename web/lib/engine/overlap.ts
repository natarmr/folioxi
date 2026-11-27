// Mirrors `overlap.py`: holdings overlap (the DIV input).
// Pairwise overlap = sum of min(weight) over shared stock ISINs; portfolio
// exposure = value_share_f * weight_{f,s}, summed across funds.
// Foreign holdings are included. Weights here are fractions (0..1).

import { totalValue, type Portfolio } from "./models";
import type { ReferenceData } from "./reference";

export interface AggregateStock {
  isin: string;
  // Kept nullable to mirror the Python model exactly; `analyze.ts` maps
  // null labels to "" when producing the UI-shaped Result.
  name: string | null;
  industry: string | null;
  exposure: number;
  fund_count: number;
  is_foreign: boolean;
}

export interface PairOverlap {
  scheme_a: string;
  scheme_b: string;
  overlap: number;
}

export interface OverlapResult {
  pairs: PairOverlap[];
  n_funds: number;
  mean_pairwise: number;
  max_pairwise: number;
  duplicated_share: number;
  top_duplicated: AggregateStock[];
  total_exposure: number;
  equity_coverage: number;
  notes: string[];
}

/** Sum of min(weight) over shared ISINs -- the project's overlap definition. */
export function pairwiseOverlap(
  weightsA: ReadonlyMap<string, number>,
  weightsB: ReadonlyMap<string, number>,
): number {
  let total = 0.0;
  for (const [isin, weightA] of weightsA) {
    const weightB = weightsB.get(isin);
    if (weightB !== undefined) total += Math.min(weightA, weightB);
  }
  return total;
}

/** Value-weighted stock exposure across all mapped schemes. */
export function aggregateExposure(
  portfolio: Portfolio,
  reference: ReferenceData,
): Map<string, AggregateStock> {
  const total = totalValue(portfolio);
  const out = new Map<string, AggregateStock>();
  if (total <= 0) return out;
  for (const scheme of portfolio.schemes) {
    if (scheme.scheme_id === null || scheme.value <= 0) continue;
    const valueShare = scheme.value / total;
    for (const h of reference.holdings(scheme.scheme_id)) {
      if (h.weight <= 0) continue;
      const cur = out.get(h.isin);
      if (cur) {
        out.set(h.isin, {
          ...cur,
          exposure: cur.exposure + valueShare * h.weight,
          fund_count: cur.fund_count + 1,
        });
      } else {
        out.set(h.isin, {
          isin: h.isin,
          name: h.name,
          industry: h.industry,
          exposure: valueShare * h.weight,
          fund_count: 1,
          is_foreign: h.is_foreign,
        });
      }
    }
  }
  return out;
}

/** Compute pairwise and portfolio-level overlap. */
export function overlapAnalytics(portfolio: Portfolio, reference: ReferenceData): OverlapResult {
  const schemes = portfolio.schemes.filter((s) => s.scheme_id !== null && s.value > 0)
    .map((s) => s as typeof s & { scheme_id: string });
  const notes: string[] = [];
  if (portfolio.unmapped_schemes.length) {
    notes.push(
      `${portfolio.unmapped_schemes.length} scheme(s) unmapped and excluded from overlap.`,
    );
  }

  const weights = new Map<string, Map<string, number>>();
  for (const scheme of schemes) {
    const byIsin = new Map<string, number>();
    for (const h of reference.holdings(scheme.scheme_id)) {
      if (h.weight > 0) byIsin.set(h.isin, h.weight);
    }
    weights.set(scheme.scheme_id, byIsin);
  }

  const pairs: PairOverlap[] = [];
  const ids = [...weights.keys()];
  for (let i = 0; i < ids.length; i += 1) {
    for (let j = i + 1; j < ids.length; j += 1) {
      pairs.push({
        scheme_a: ids[i],
        scheme_b: ids[j],
        overlap: pairwiseOverlap(weights.get(ids[i])!, weights.get(ids[j])!),
      });
    }
  }
  const meanPair = pairs.length ? pairs.reduce((s, p) => s + p.overlap, 0.0) / pairs.length : 0.0;
  const maxPair = pairs.length ? Math.max(...pairs.map((p) => p.overlap)) : 0.0;

  const exposure = aggregateExposure(portfolio, reference);
  const exposures = [...exposure.values()];
  const totalExposure = exposures.reduce((s, x) => s + x.exposure, 0.0);
  const duplicated = exposures.filter((x) => x.fund_count >= 2);
  const dupShare = totalExposure > 0
    ? duplicated.reduce((s, x) => s + x.exposure, 0.0) / totalExposure
    : 0.0;
  const topDup = [...duplicated]
    .sort((a, b) => b.exposure - a.exposure)
    .slice(0, 10);

  let equityCov = 0.0;
  if (totalValue(portfolio) > 0 && schemes.length) {
    let sum = 0.0;
    for (const scheme of schemes) {
      for (const h of reference.holdings(scheme.scheme_id)) sum += h.weight;
    }
    equityCov = sum / schemes.length;
  }

  if (schemes.length < 2) {
    notes.push(
      "Fewer than two mapped funds: pairwise overlap is not meaningful " +
      "(DIV is reported as neutral).",
    );
  }
  return {
    pairs,
    n_funds: schemes.length,
    mean_pairwise: meanPair,
    max_pairwise: maxPair,
    duplicated_share: dupShare,
    top_duplicated: topDup,
    total_exposure: totalExposure,
    equity_coverage: equityCov,
    notes,
  };
}
