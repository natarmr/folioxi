// The reduced, PII-scanned Result produced by the engine. Only public
// fund identifiers and derived numbers ever reach the browser.
export type StatCode = "DIV" | "RET" | "FEE" | "CON" | "DSC" | "RSK";
export type Tier = "bronze" | "silver" | "gold" | "crimson" | "icon" | "blue";

export interface Result {
  schema_version: string;
  as_of: string;
  source: string;
  n_schemes: number;
  overall: number;
  tier: string;
  archetype: string;
  composition: string;
  stats: Record<StatCode, number | null>;
  stat_labels: Record<StatCode, string>;
  analytics: {
    xirr: { rate: number | null; reason?: string | null };
    benchmark?: { benchmark_xirr?: { rate: number | null }; terminal_value?: number };
    excess_return: number | null;
    overlap: {
      n_funds: number;
      mean_pairwise: number | null;
      max_pairwise: number | null;
      duplicated_share: number | null;
      top_duplicated: Array<{
        isin: string;
        name: string;
        industry: string;
        exposure: number;
        fund_count: number;
        is_foreign: boolean;
      }>;
    };
    fees: {
      rows: Array<{ scheme_id: string; plan: string; value: number; ter: number; annual_cost_inr: number }>;
      weighted_ter: number | null;
      annual_cost_inr: number | null;
      benchmark_ter?: number | null;
      excess_ter?: number | null;
      projection?: Record<string, number>;
    };
    concentration: {
      top10_share: number | null;
      top10_stocks: Array<{ isin: string; name: string; industry: string; exposure: number; fund_count: number }>;
      sectors: Array<{ sector: string; exposure: number }>;
      foreign_share?: number | null;
      hhi?: number;
    };
    discipline: { sip_count: number; active_months: number; span_months: number; continuity: number | null; regularity: number | null };
    volatility: { annualized_vol: number | null; daily_obs: number; coverage: number | null };
  };
  warnings: string[];
  data_needs: string[];
  unmapped_schemes: Array<{ scheme_name: string; isin: string | null; reason: string }>;
}
