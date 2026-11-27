// Mirrors `reference.py`: the read-only seam between the engine and the
// contract access layer. No loader is provided -- in the browser the caller
// supplies a provider (see `adapter.ts` for one built from plain datasets).

import type { ISODate } from "./dates";
import type { Holding, NavPoint, PlanIsinEntry } from "./models";

/** The Python `ReferenceData` protocol, expressed as a TS interface. */
export interface ReferenceData {
  /** All canonical schemes and their CAS ISINs / name aliases. */
  plan_isins(): readonly PlanIsinEntry[];
  /** Equity holdings (fractions of NAV) for a canonical scheme. */
  holdings(scheme_id: string): readonly Holding[];
  /** Latest valid NAV per canonical scheme id. */
  latest_nav(scheme_ids: Iterable<string>): Record<string, number>;
  /** Daily NAV history for a scheme over an inclusive date window. */
  nav_history(scheme_id: string, start: ISODate, end: ISODate): readonly NavPoint[];
  /** Total TER (fraction, e.g. 0.0215) for the held plan. */
  total_ter(scheme_id: string, plan: string): number | null;
  /** Daily NAV history of the benchmark index fund. */
  benchmark_nav_history(start: ISODate, end: ISODate): readonly NavPoint[];
  /** Total TER (fraction) of the same benchmark index fund. */
  benchmark_ter(): number | null;
  /** Canonical scheme id of the benchmark fund, if it is in the universe. */
  benchmark_scheme_id(): string | null;
}

/** Convenience camelCase variant; `toReferenceData` adapts it to the protocol. */
export interface CamelReferenceData {
  planIsins(): readonly PlanIsinEntry[];
  holdings(scheme_id: string): readonly Holding[];
  latestNav(scheme_ids: Iterable<string>): Record<string, number>;
  navHistory(scheme_id: string, start: ISODate, end: ISODate): readonly NavPoint[];
  totalTer(scheme_id: string, plan: string): number | null;
  benchmarkNavHistory(start: ISODate, end: ISODate): readonly NavPoint[];
  benchmarkTer(): number | null;
  benchmarkSchemeId(): string | null;
}

function bound<T>(obj: object, key: string): T | undefined {
  const candidate = (obj as Record<string, unknown>)[key];
  return typeof candidate === "function" ? (candidate.bind(obj) as T) : undefined;
}

/**
 * Accept either naming convention and return the snake_case protocol the
 * analytics use. Pure with respect to the provider (it only wraps methods).
 */
export function toReferenceData(
  provider: ReferenceData | CamelReferenceData,
): ReferenceData {
  const self = provider as object;
  const need = <T>(a: T | undefined, b: T | undefined, name: string): T => {
    const found = a ?? b;
    if (found === undefined) throw new Error(`ReferenceData provider is missing ${name}.`);
    return found;
  };
  return {
    plan_isins: need(
      bound<ReferenceData["plan_isins"]>(self, "plan_isins"),
      bound<ReferenceData["plan_isins"]>(self, "planIsins"), "plan_isins()",
    ),
    holdings: need(bound<ReferenceData["holdings"]>(self, "holdings"), undefined, "holdings()"),
    latest_nav: need(
      bound<ReferenceData["latest_nav"]>(self, "latest_nav"),
      bound<ReferenceData["latest_nav"]>(self, "latestNav"), "latest_nav()",
    ),
    nav_history: need(
      bound<ReferenceData["nav_history"]>(self, "nav_history"),
      bound<ReferenceData["nav_history"]>(self, "navHistory"), "nav_history()",
    ),
    total_ter: need(
      bound<ReferenceData["total_ter"]>(self, "total_ter"),
      bound<ReferenceData["total_ter"]>(self, "totalTer"), "total_ter()",
    ),
    benchmark_nav_history: need(
      bound<ReferenceData["benchmark_nav_history"]>(self, "benchmark_nav_history"),
      bound<ReferenceData["benchmark_nav_history"]>(self, "benchmarkNavHistory"),
      "benchmark_nav_history()",
    ),
    benchmark_ter: need(
      bound<ReferenceData["benchmark_ter"]>(self, "benchmark_ter"),
      bound<ReferenceData["benchmark_ter"]>(self, "benchmarkTer"), "benchmark_ter()",
    ),
    benchmark_scheme_id: need(
      bound<ReferenceData["benchmark_scheme_id"]>(self, "benchmark_scheme_id"),
      bound<ReferenceData["benchmark_scheme_id"]>(self, "benchmarkSchemeId"),
      "benchmark_scheme_id()",
    ),
  };
}
