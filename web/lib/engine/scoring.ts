// Mirrors `scoring.py`: transparent 0-99 scoring, rating and archetype.
// Pure arithmetic -- no data access, no I/O.

import { mappedSchemes, type Portfolio } from "./models";
import type { OverlapResult } from "./overlap";
import type { FeeResult } from "./fees";
import type { ConcentrationResult } from "./concentration";
import type { DisciplineResult } from "./discipline";
import type { VolatilityResult } from "./volatility";
import type { BenchmarkResult } from "./benchmark";
import { benchmarkRate } from "./benchmark";
import { pyRound } from "./pycompat";
import type { Rating, StatCode, Stats } from "./result";

export const WEIGHTS: Readonly<Record<StatCode, number>> = {
  DIV: 0.15, RET: 0.20, FEE: 0.15, CON: 0.15, DSC: 0.15, RSK: 0.20,
};

// FEE anchors: 0.5% TER scores 99, 3.0% TER scores 1 (linear, slope 4000).
// The stat is deliberately absolute for v1 by product decision, even though
// contract change 1.0.1 supplies the benchmark TER for optional analytics.
export const FEE_FLOOR_TER = 0.005;
export const FEE_SLOPE = 4000.0;

const STAT_ORDER: readonly StatCode[] = ["DIV", "RET", "FEE", "CON", "DSC", "RSK"];

function score(value: number): number {
  return Math.max(1, Math.min(99, pyRound(value)));
}

export interface ScoreInputs {
  portfolio: Portfolio;
  overlap: OverlapResult;
  excess_return: number | null;
  fees: FeeResult;
  concentration: ConcentrationResult;
  discipline: DisciplineResult;
  volatility: VolatilityResult;
}

export interface ScoreOutput {
  stats: Stats;
  rating: Rating;
  data_needs: string[];
}

export function scoreStats(input: ScoreInputs): ScoreOutput {
  const notes: string[] = [];
  const needs: string[] = [];
  const { portfolio, overlap, excess_return, fees, concentration, discipline, volatility } = input;

  // DIV -- lower overlap is healthier.
  let div: number | null;
  if (overlap.n_funds < 2) {
    div = 60;
    notes.push("DIV is neutral (60) for a single fund; overlap needs 2+ funds.");
  } else {
    const penalty = 0.5 * overlap.mean_pairwise + 0.5 * overlap.duplicated_share;
    div = score(99.0 * (1.0 - penalty));
  }

  // RET -- +/- 1 percentage point of annual excess = +/- ~5 pts.
  let ret: number | null;
  if (excess_return === null) {
    ret = null;
    needs.push(
      "RET unavailable: need dated purchase/redemption amounts and a terminal " +
      "NAV to compute XIRR (manual entry with no purchases hits this).",
    );
  } else {
    ret = score(50.0 + 490.0 * excess_return);
  }

  // FEE -- absolute value-weighted Total TER by product decision for v1.
  let fee: number | null;
  if (fees.weighted_ter === null) {
    fee = null;
    if (fees.total_value <= 0) {
      needs.push("FEE unavailable: current holding value is zero, so there is no base to weight fees by.");
    } else {
      needs.push("FEE unavailable: need Total TER for the held plan.");
    }
  } else {
    fee = score(99.0 - FEE_SLOPE * Math.max(0.0, fees.weighted_ter - FEE_FLOOR_TER));
    if (fees.weighted_ter <= FEE_FLOOR_TER) {
      notes.push("Portfolio TER is at or below the 0.5% anchor; FEE is capped at 99.");
    }
    if (fees.excess_ter === null) {
      notes.push(
        "FEE scored on absolute TER by product decision; this provider has " +
        "no benchmark TER, so excess cost vs benchmark is not reported.",
      );
    }
  }

  // CON -- top-10 stock share and largest sector share, weighted 60/40.
  let con: number | null;
  if (concentration.total_exposure <= 0) {
    con = null;
    needs.push("CON unavailable: need per-fund equity holdings with industry labels.");
  } else {
    const topSector = concentration.sectors.length ? concentration.sectors[0].exposure : 0.0;
    const conPenalty = 0.6 * concentration.top10_share + 0.4 * topSector;
    con = score(99.0 * (1.0 - conPenalty));
  }

  // DSC -- continuity and regularity of recurring purchases, weighted 60/40.
  const dsc = discipline.sip_count === 0
    ? 0
    : score(99.0 * (0.6 * discipline.continuity + 0.4 * discipline.regularity));

  // RSK -- 10% annualised vol is 'calm' (99), 30% is 'wild' (1).
  let rsk: number | null;
  if (volatility.annualized_vol === null) {
    rsk = null;
    needs.push(
      "RSK unavailable: need trailing-365-day daily NAV per scheme from the " +
      "contract access layer.",
    );
  } else {
    rsk = score(99.0 - 490.0 * Math.max(0.0, volatility.annualized_vol - 0.10));
  }

  const stats: Stats = { DIV: div, RET: ret, FEE: fee, CON: con, DSC: dsc, RSK: rsk };

  const available = STAT_ORDER.filter((k) => stats[k] !== null);
  let overall: number;
  let tier: string;
  if (!available.length) {
    overall = 0;
    tier = "bronze";
    notes.push("No stat could be computed; rating is provisional.");
  } else {
    const weightSum = available.reduce((s, k) => s + WEIGHTS[k], 0.0);
    overall = pyRound(
      available.reduce((s, k) => s + WEIGHTS[k] * (stats[k] as number), 0.0) / weightSum,
    );
    if (available.length < 6) {
      notes.push(
        `Overall uses ${available.length}/6 stats (weights renormalised over available stats).`,
      );
    }
    tier = overall >= 80 ? "icon" : overall >= 60 ? "gold" : overall >= 40 ? "silver" : "bronze";
  }

  const archetypeResult = archetype(stats, portfolio, overall);
  return {
    stats,
    rating: { overall, tier, archetype: archetypeResult, notes },
    data_needs: needs,
  };
}

export function archetype(stats: Stats, portfolio: Portfolio, overall: number): string {
  const mapped = mappedSchemes(portfolio);
  const indexShare = mapped.length
    ? mapped.reduce((s, x) => s + (x.is_index ? 1 : 0), 0) / mapped.length
    : 0.0;
  const values = STAT_ORDER.map((k) => stats[k]);
  if (values.every((v) => v !== null) && Math.min(...(values as number[])) >= 60 && overall >= 75) {
    return "The All-Rounder";
  }
  if (stats.DIV !== null && stats.DIV < 40 && mapped.length >= 3) return "The Overlapper";
  if (indexShare >= 0.5) return "Index Hugger";
  if (stats.RSK !== null && stats.RSK < 40) return "The Rollercoaster";
  if (stats.CON !== null && stats.CON < 40) return "The Concentrator";
  if (stats.FEE !== null && stats.FEE < 60) return "The Fee Payer";
  if (stats.RET !== null && stats.RET < 40) return "The Underperformer";
  if (stats.DSC !== null && stats.DSC >= 85) return "SIP Machine";
  return "The Mixed Bag";
}

/** Annualised portfolio XIRR minus benchmark XIRR, or null if either is missing. */
export function benchmarkExcess(
  portfolioXirr: { rate?: number | null } | null,
  benchmark: BenchmarkResult | { rate: number | null },
): number | null {
  const rate = portfolioXirr?.rate;
  const benchRate = "benchmark_xirr" in benchmark ? benchmarkRate(benchmark) : benchmark.rate;
  if (rate === null || rate === undefined || benchRate === null || benchRate === undefined) {
    return null;
  }
  return Number(rate) - Number(benchRate);
}
