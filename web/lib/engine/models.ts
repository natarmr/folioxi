// Mirrors `models.py`: the internal, PII-free types of the analysis engine.
// Only public fund identifiers and dated money movements live here.
// No pydantic: these are plain interfaces plus pure helper functions.

import type { ISODate } from "./dates";

export type TxnKind =
  | "purchase"
  | "sip"
  | "switch_in"
  | "dividend_reinvest"
  | "redemption"
  | "switch_out"
  | "dividend_payout";

/** Money moving from the investor into the fund (negative investor cash flow). */
export const OUTFLOW_KINDS: ReadonlySet<TxnKind> = new Set<TxnKind>([
  "purchase", "sip", "switch_in", "dividend_reinvest",
]);

/** Money moving from the fund back to the investor (positive investor cash flow). */
export const INFLOW_KINDS: ReadonlySet<TxnKind> = new Set<TxnKind>([
  "redemption", "switch_out", "dividend_payout",
]);

export interface Transaction {
  date: ISODate;
  kind: TxnKind;
  units: number;
  amount: number;
  price: number | null;
  unit_balance: number | null;
}

/** Investor-perspective cash flow: negative for money paid in. */
export function cashflow(t: Transaction): number {
  return INFLOW_KINDS.has(t.kind) ? t.amount : -t.amount;
}

export interface UnmappedScheme {
  scheme_name: string;
  isin: string | null;
  /** Extra field carried from the Python model; the UI shape ignores it. */
  plan?: string | null;
  reason: string;
}

export interface SchemeHolding {
  scheme_id: string | null;
  scheme_name: string;
  isin?: string | null;
  plan?: string | null;
  option?: string | null;
  is_index: boolean;
  transactions: Transaction[];
  closing_units: number;
  nav: number | null;
  value: number;
}

/** A scheme that has been joined to a canonical scheme_id. */
export type MappedScheme = SchemeHolding & { scheme_id: string };

/** Sum of investor cash flows while the position was open (excl. terminal value). */
export function netInvested(s: SchemeHolding): number {
  let total = 0.0;
  for (const t of s.transactions) total += cashflow(t);
  return total;
}

export interface Portfolio {
  schemes: SchemeHolding[];
  unmapped_schemes: UnmappedScheme[];
  valuation_date: ISODate;
  /** "cas" | "cdsl" | "manual" (or another caller-supplied label). */
  source: string;
  warnings: string[];
}

export function totalValue(p: Portfolio): number {
  let total = 0.0;
  for (const s of p.schemes) total += s.value;
  return total;
}

export function mappedSchemes(p: Portfolio): MappedScheme[] {
  return p.schemes.filter((s): s is MappedScheme => s.scheme_id !== null);
}

// ---------------------------------------------------------------------------
// Reference-data shapes (mirror contract_adapter.py's public row shapes).
// The engine never loads these; a ReferenceData provider supplies them.
// ---------------------------------------------------------------------------

export interface PlanIsinEntry {
  scheme_id: string;
  isins: string[];
  amfi_codes: string[];
  aliases: string[];
  plan: string | null;
  option: string | null;
  is_index: boolean;
  benchmark_scheme_id: string | null;
}

/** One stock row from a scheme's monthly disclosure; `weight` is a fraction 0..1. */
export interface Holding {
  isin: string;
  name: string | null;
  industry: string | null;
  weight: number;
  is_foreign: boolean;
}

export interface NavPoint {
  date: ISODate;
  nav: number;
}

/** Friction-free manual entry (no CAS file). Purchases are plain plain-object rows. */
export interface ManualEntry {
  scheme_name: string;
  isin?: string | null;
  plan?: string | null;
  option?: string | null;
  units: number;
  nav?: number | null;
  purchases: Array<Record<string, unknown>>;
}
