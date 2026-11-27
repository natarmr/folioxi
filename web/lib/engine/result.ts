// The public Result type. Structurally compatible with `web/lib/types.ts`
// (`Result`), with richer optional analytics fields that the UI may ignore.
// No PII, no investor fields: only public identifiers and derived numbers.

import type { UnmappedScheme } from "./models";
import type { XirrResult } from "./xirr";
import type { BenchmarkResult } from "./benchmark";
import type { OverlapResult } from "./overlap";
import type { FeeResult } from "./fees";
import type { ConcentrationResult } from "./concentration";
import type { DisciplineResult } from "./discipline";
import type { VolatilityResult } from "./volatility";

export type StatCode = "DIV" | "RET" | "FEE" | "CON" | "DSC" | "RSK";

export interface Stats {
  DIV: number | null;
  RET: number | null;
  FEE: number | null;
  CON: number | null;
  DSC: number | null;
  RSK: number | null;
}

export interface Rating {
  overall: number;
  tier: string;
  archetype: string;
  notes: string[];
}

/** UI-facing stock row: nullable Python labels become "" (see README). */
export interface ResultAggregateStock {
  isin: string;
  name: string;
  industry: string;
  exposure: number;
  fund_count: number;
  is_foreign: boolean;
}

/** UI-facing fee row: null plan -> "", null TER -> 0 (see README). */
export interface ResultFeeRow {
  scheme_id: string;
  plan: string;
  value: number;
  ter: number;
  annual_cost_inr: number;
  /** Extra field: true when the provider had no Total TER for this plan. */
  ter_missing?: boolean;
}

export interface Analytics {
  xirr: XirrResult;
  benchmark: BenchmarkResult;
  excess_return: number | null;
  overlap: Omit<OverlapResult, "top_duplicated"> & {
    top_duplicated: ResultAggregateStock[];
  };
  fees: Omit<FeeResult, "rows"> & { rows: ResultFeeRow[] };
  concentration: Omit<ConcentrationResult, "top10_stocks"> & {
    top10_stocks: ResultAggregateStock[];
  };
  discipline: DisciplineResult;
  volatility: VolatilityResult;
}

export interface Result {
  schema_version: string;
  as_of: string;
  source: string;
  n_schemes: number;
  unmapped_schemes: UnmappedScheme[];
  stats: Stats;
  overall: number;
  tier: string;
  archetype: string;
  composition: string;
  stat_labels: Record<StatCode, string>;
  analytics: Analytics;
  warnings: string[];
  data_needs: string[];
}
