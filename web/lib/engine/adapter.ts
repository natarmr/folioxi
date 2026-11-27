// Mirrors `contract_adapter.py`: the single translation point between the
// frozen contract datasets (PERCENT weights/TER, lower-case enums) and the
// engine (FRACTIONS 0..1, title-case enums). There are NO loaders here: in the
// browser the caller supplies already-loaded plain row arrays. Never invent a
// synthetic cash row, and never guess a benchmark scheme.

import type { ISODate } from "./dates";
import type { Holding, NavPoint, PlanIsinEntry } from "./models";
import type { ReferenceData } from "./reference";

/** Mirrors `BENCHMARK` from `contract/schemas.py`. */
export const DEFAULT_BENCHMARK = {
  scheme_id: "BENCH_NIFTY50_HDFC_DG",
  amfi_code: "119063",
  name: "HDFC Nifty 50 Index Fund - Direct Plan - Growth Option",
} as const;

export interface FundMasterRow {
  scheme_id: string;
  amc: string;
  scheme_name: string;
  category: string;
  is_benchmark: boolean;
  [key: string]: unknown;
}
export interface PlanIsinRow {
  mapping_id: string;
  scheme_id: string;
  amfi_code: string;
  isin: string | null;
  plan: "direct" | "regular" | "unknown";
  option: "growth" | "idcw" | "other" | "unknown";
  [key: string]: unknown;
}
export interface ContractHoldingRow {
  month: string;
  scheme_id: string;
  stock_isin: string;
  canonical_name: string;
  industry: string | null;
  weight_pct: number;
  is_foreign: boolean;
  [key: string]: unknown;
}
export interface TerRow {
  month: string;
  scheme_id: string;
  plan: "direct" | "regular";
  base_ter_pct?: number | null;
  total_ter_pct: number;
  [key: string]: unknown;
}
export interface NavRow {
  date: ISODate;
  amfi_code: string;
  scheme_id: string | null;
  nav: number;
  plan: string;
  option: string;
  is_benchmark: boolean;
  [key: string]: unknown;
}
export interface AliasRow {
  variant_name: string;
  scheme_id: string;
  [key: string]: unknown;
}

/** Plain, already-loaded contract datasets for one month. */
export interface ContractBundle {
  month?: string;
  fund_master: readonly FundMasterRow[];
  plan_isins: readonly PlanIsinRow[];
  holdings: readonly ContractHoldingRow[];
  nav_history: readonly NavRow[];
  ter: readonly TerRow[];
  aliases: readonly AliasRow[];
  benchmark?: { scheme_id: string; amfi_code: string; name?: string };
}

/** Contract weights/TER are PERCENT; engine fractions are 0..1. */
export function percentToFraction(pct: number): number {
  return pct / 100.0;
}

/** Python `str.title()` for ASCII cased words (letters after any non-letter). */
export function titleCase(value: unknown): string | null {
  const text = value === null || value === undefined ? "" : String(value);
  if (!text) return null;
  return text.replace(/[A-Za-z]+/g, (word) => word[0].toUpperCase() + word.slice(1).toLowerCase());
}

/** Python `_clean_text`: null/NaN/empty sentinel -> null, else trimmed text. */
export function cleanText(value: unknown): string | null {
  if (value === null || value === undefined) return null;
  if (typeof value === "number" && Number.isNaN(value)) return null;
  const text = String(value).trim();
  return ["", "nan", "none", "null"].includes(text.toLowerCase()) ? null : text;
}

/** One contract stock row -> engine Holding (weight converted to a fraction). */
export function contractToHolding(row: ContractHoldingRow): Holding {
  return {
    isin: String(row.stock_isin),
    name: cleanText(row.canonical_name),
    industry: cleanText(row.industry),
    weight: percentToFraction(Number(row.weight_pct)),
    is_foreign: Boolean(row.is_foreign),
  };
}

/** Contract `total_ter_pct` -> engine fraction, preserving missing values. */
export function terFraction(value: unknown): number | null {
  if (value === null || value === undefined) return null;
  const num = Number(value);
  return Number.isNaN(num) ? null : percentToFraction(num);
}

/**
 * Build a loader-free ReferenceData from plain contract rows. All methods are
 * pure: they filter the supplied arrays on every call and keep no cache.
 */
export function createContractReference(bundle: ContractBundle): ReferenceData {
  const benchId = String(bundle.benchmark?.scheme_id ?? DEFAULT_BENCHMARK.scheme_id);
  const benchAmfi = String(bundle.benchmark?.amfi_code ?? DEFAULT_BENCHMARK.amfi_code);

  const planIsins = (): readonly PlanIsinEntry[] => {
    const aliasMap = new Map<string, string[]>();
    for (const row of bundle.aliases) {
      const sid = String(row.scheme_id);
      const names = aliasMap.get(sid);
      if (names) names.push(String(row.variant_name));
      else aliasMap.set(sid, [String(row.variant_name)]);
    }
    const entries: PlanIsinEntry[] = [];
    for (const fund of bundle.fund_master) {
      const sid = String(fund.scheme_id);
      const planRows = bundle.plan_isins.filter((r) => String(r.scheme_id) === sid);
      const isins = planRows
        .filter((r) => r.isin !== null && r.isin !== undefined)
        .map((r) => String(r.isin));
      const amfiCodes = planRows
        .map((r) => String(r.amfi_code ?? "").trim())
        .filter((code) => code !== "");
      const primary = planRows.filter((r) => r.plan === "direct");
      const source = primary.length ? primary : planRows;
      const plan = source.length ? titleCase(source[0].plan) : null;
      const option = source.length ? titleCase(source[0].option) : null;
      const names = [...(aliasMap.get(sid) ?? [])];
      const fullName = String(fund.scheme_name);
      names.push(fullName);
      if (fullName.includes("(")) names.push(fullName.split("(")[0].trim());
      const category = String(fund.category).toLowerCase();
      entries.push({
        scheme_id: sid,
        isins,
        amfi_codes: amfiCodes,
        aliases: names,
        plan,
        option,
        is_index: category.includes("index") || sid === benchId,
        benchmark_scheme_id: sid === benchId ? benchId : null,
      });
    }
    return entries;
  };

  const holdings = (schemeId: string): readonly Holding[] =>
    bundle.holdings
      .filter((row) => String(row.scheme_id) === schemeId)
      .map(contractToHolding);

  const latestNav = (schemeIds: Iterable<string>): Record<string, number> => {
    const wanted = new Set(schemeIds);
    const best = new Map<string, NavRow>();
    for (const row of bundle.nav_history) {
      if (row.scheme_id === null || !wanted.has(row.scheme_id)) continue;
      if (!(row.nav > 0)) continue;
      const current = best.get(row.scheme_id);
      if (!current || String(row.date) > String(current.date)) best.set(row.scheme_id, row);
    }
    const out: Record<string, number> = {};
    for (const [sid, row] of best) out[sid] = Number(row.nav);
    return out;
  };

  const navigate = (rows: readonly NavRow[], start: ISODate, end: ISODate): readonly NavPoint[] =>
    rows
      .filter((row) => String(row.date) >= start && String(row.date) <= end)
      .map((row) => ({ date: String(row.date).slice(0, 10), nav: Number(row.nav) }));

  const navHistory = (schemeId: string, start: ISODate, end: ISODate): readonly NavPoint[] =>
    navigate(
      bundle.nav_history.filter((row) => String(row.scheme_id) === schemeId), start, end,
    );

  const benchmarkNavHistory = (start: ISODate, end: ISODate): readonly NavPoint[] =>
    navigate(bundle.nav_history.filter((row) => row.is_benchmark === true), start, end);

  const totalTer = (schemeId: string, plan: string): number | null => {
    const wanted = (plan || "").toLowerCase();
    const row = bundle.ter.find(
      (r) => String(r.scheme_id) === schemeId && String(r.plan).toLowerCase() === wanted,
    );
    return row ? terFraction(row.total_ter_pct) : null;
  };

  const benchmarkTer = (): number | null => {
    const direct = totalTer(benchId, "Direct");
    if (direct !== null) return direct;
    const planRow = bundle.plan_isins.find((r) => String(r.amfi_code).trim() === benchAmfi);
    return planRow ? totalTer(String(planRow.scheme_id), "Direct") : null;
  };

  return {
    plan_isins: planIsins,
    holdings,
    latest_nav: latestNav,
    nav_history: navHistory,
    total_ter: totalTer,
    benchmark_nav_history: benchmarkNavHistory,
    benchmark_ter: benchmarkTer,
    benchmark_scheme_id: () => benchId,
  };
}
