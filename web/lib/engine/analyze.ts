// Mirrors `analyze.py`: the public entry point.
// `analyze(portfolio, reference) -> Result`. Stateless by construction: all
// inputs arrive as arguments, everything is returned, nothing is cached or
// written. No loader is imported -- a ReferenceData provider is required.

import { addDays, minDate } from "./dates";
import { cashflow, mappedSchemes, totalValue, type Portfolio } from "./models";
import { toReferenceData, type CamelReferenceData, type ReferenceData } from "./reference";
import { xirr, withTerminalValue, type CashFlow } from "./xirr";
import { replayBenchmark } from "./benchmark";
import { overlapAnalytics, type AggregateStock } from "./overlap";
import { feeDrag, type FeeRow } from "./fees";
import { concentration } from "./concentration";
import { sipDiscipline } from "./discipline";
import { portfolioVolatility } from "./volatility";
import { benchmarkExcess, scoreStats } from "./scoring";
import type {
  Result, ResultAggregateStock, ResultFeeRow, StatCode,
} from "./result";

export const SCHEMA_VERSION = "1.1";

export const STAT_LABELS: Readonly<Record<StatCode, string>> = {
  DIV: "Diversification (overlap)",
  RET: "Return vs benchmark",
  FEE: "Annual fee drag",
  CON: "Concentration",
  DSC: "SIP discipline",
  RSK: "Current-basket volatility (constant weights, not your historical risk)",
};

function mapStock(s: AggregateStock): ResultAggregateStock {
  return {
    isin: s.isin,
    name: s.name ?? "",
    industry: s.industry ?? "",
    exposure: s.exposure,
    fund_count: s.fund_count,
    is_foreign: s.is_foreign,
  };
}

function mapFeeRow(row: FeeRow): ResultFeeRow {
  return {
    scheme_id: row.scheme_id,
    plan: row.plan ?? "",
    value: row.value,
    ter: row.ter ?? 0.0,
    ...(row.ter === null ? { ter_missing: true } : {}),
    annual_cost_inr: row.annual_cost_inr,
  };
}

/** Compute all six stats, the overall rating, tier and archetype. */
export function analyze(
  portfolio: Portfolio,
  reference: ReferenceData | CamelReferenceData,
): Result {
  const ref = toReferenceData(reference);

  const flows: CashFlow[] = [];
  for (const scheme of portfolio.schemes) {
    for (const txn of scheme.transactions) flows.push([txn.date, cashflow(txn)]);
  }
  const portfolioXirr = xirr(
    withTerminalValue(flows, portfolio.valuation_date, totalValue(portfolio)),
  );

  const earliest = minDate(flows.map(([d]) => d)) ?? addDays(portfolio.valuation_date, -365);
  const benchmark = replayBenchmark(
    flows,
    ref.benchmark_nav_history(earliest, portfolio.valuation_date),
    portfolio.valuation_date,
  );
  const excess = benchmarkExcess(portfolioXirr, benchmark);

  const overlap = overlapAnalytics(portfolio, ref);
  const fees = feeDrag(portfolio, ref);
  const conc = concentration(portfolio, ref);
  const disc = sipDiscipline(portfolio);
  const vol = portfolioVolatility(portfolio, ref);

  const scored = scoreStats({
    portfolio,
    overlap,
    excess_return: excess,
    fees,
    concentration: conc,
    discipline: disc,
    volatility: vol,
  });
  let stats = scored.stats;
  let rating = scored.rating;
  const needs = scored.data_needs;

  if (totalValue(portfolio) <= 0) {
    // A fully redeemed portfolio has no current holdings to describe. The
    // realised XIRR remains in analytics, but the six card stats are blank.
    stats = { DIV: null, RET: null, FEE: null, CON: null, DSC: null, RSK: null };
    rating = {
      overall: 0,
      tier: "bronze",
      archetype: "No Open Holdings",
      notes: ["Portfolio value is zero: card stats are not meaningful."],
    };
    needs.push("No current holdings: add an open position to compute card stats.");
  }

  const mapped = mappedSchemes(portfolio);
  let composition: string;
  if (mapped.length) {
    const indexShare = mapped.reduce((s, x) => s + (x.is_index ? 1 : 0), 0) / mapped.length;
    composition = indexShare >= 0.999
      ? "index_only"
      : indexShare >= 0.5 ? "index_majority" : "mixed";
  } else {
    composition = "none";
  }

  const warnings: string[] = [...portfolio.warnings];
  for (const block of [
    portfolioXirr.notes, benchmark.notes, overlap.notes, fees.notes,
    conc.notes, disc.notes, vol.notes, rating.notes,
  ]) {
    warnings.push(...block);
  }
  if (portfolioXirr.rate === null && portfolioXirr.reason) {
    warnings.push(`Portfolio XIRR: ${portfolioXirr.reason}`);
  }

  return {
    schema_version: SCHEMA_VERSION,
    as_of: portfolio.valuation_date,
    source: portfolio.source,
    n_schemes: mapped.length,
    unmapped_schemes: portfolio.unmapped_schemes.map((u) => ({ ...u })),
    stats,
    overall: rating.overall,
    tier: rating.tier,
    archetype: rating.archetype,
    composition,
    stat_labels: { ...STAT_LABELS },
    analytics: {
      xirr: portfolioXirr,
      benchmark,
      excess_return: excess,
      overlap: { ...overlap, top_duplicated: overlap.top_duplicated.map(mapStock) },
      fees: { ...fees, rows: fees.rows.map(mapFeeRow) },
      concentration: { ...conc, top10_stocks: conc.top10_stocks.map(mapStock) },
      discipline: disc,
      volatility: vol,
    },
    warnings,
    data_needs: needs,
  };
}
