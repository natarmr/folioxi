// Python-compatibility helpers shared by the CAS reducers. Mirrors the small
// primitives at the top of `engine/ingest.py`: _as_dict, _parse_date, _norm,
// _txn_kind, _is_investment_txn, _txn_label, _to_transaction, _closing_units and
// _SchemeMapper. Pure TypeScript, no Node/DOM APIs, no module-level state.

import type { ISODate } from "../engine/dates";
import { INFLOW_KINDS } from "../engine/models";
import type { Transaction, TxnKind } from "../engine/models";
import type { PlanIsinEntry } from "../engine/models";

// ---------------------------------------------------------------------------
// Python value semantics
// ---------------------------------------------------------------------------

function typeName(value: unknown): string {
  if (value === null) return "NoneType";
  if (Array.isArray(value)) return "list";
  if (typeof value === "object") {
    return (value as { constructor?: { name?: string } }).constructor?.name ?? "object";
  }
  return typeof value;
}

/** Python truthiness for the scalar/container values that appear in CAS data. */
export function pyTruthy(value: unknown): boolean {
  if (value === null || value === undefined || value === false) return false;
  if (typeof value === "number") return value !== 0 && !Number.isNaN(value);
  if (typeof value === "string") return value.length > 0;
  if (Array.isArray(value)) return value.length > 0;
  // A pydantic model is truthy even when empty; plain objects are treated alike.
  return true;
}

/** `a or b or c` with Python truthiness. Returns `undefined` if all are falsy. */
export function firstTruthy(...values: unknown[]): unknown {
  for (const value of values) if (pyTruthy(value)) return value;
  return undefined;
}

/** Python's `value in (None, "")` membership test. */
export function isNoneOrEmpty(value: unknown): boolean {
  return value === null || value === undefined || value === "";
}

export function hasOwn(record: Record<string, unknown>, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(record, key);
}

export function get(record: Record<string, unknown>, key: string): unknown {
  return record[key];
}

/** Python `repr()` for the string used in the date error message. */
function pyRepr(text: string): string {
  const quote = text.includes("'") && !text.includes('"') ? '"' : "'";
  const escaped = text
    .replace(/\\/g, "\\\\")
    .replace(/\n/g, "\\n")
    .replace(/\r/g, "\\r")
    .replace(/\t/g, "\\t")
    .replace(new RegExp(quote, "g"), `\\${quote}`);
  return quote + escaped + quote;
}

/**
 * `_as_dict`: accept a plain mapping/object or a pydantic-like object exposing
 * `model_dump()` / `dict()`. Arrays and scalars raise, as Python does.
 */
export function asRecord(value: unknown): Record<string, unknown> {
  if (typeof value === "object" && value !== null && !Array.isArray(value)) {
    const obj = value as Record<string, unknown>;
    for (const attr of ["model_dump", "dict"]) {
      const fn = obj[attr];
      if (typeof fn === "function") return asRecord(fn.call(obj));
    }
    return obj;
  }
  if (value !== null && value !== undefined && typeof value === "object") {
    const obj = value as Record<string, unknown>;
    for (const attr of ["model_dump", "dict"]) {
      const fn = obj[attr];
      if (typeof fn === "function") return asRecord(fn.call(obj));
    }
  }
  throw new TypeError(`Unsupported CAS object of type ${typeName(value)}`);
}

/** Python `float()`: numbers pass through, numeric strings are parsed. */
export function pyFloat(value: unknown): number {
  if (typeof value === "number") return value;
  if (typeof value === "string") {
    const text = value.trim().replace(/_/g, "");
    if (text === "") throw new TypeError("float() argument must be a string or a real number, not 'str'");
    if (/^[+-]?inf(inity)?$/i.test(text)) return text.startsWith("-") ? -Infinity : Infinity;
    if (/^[+-]?nan$/i.test(text)) return NaN;
    const parsed = Number(text);
    if (Number.isNaN(parsed)) throw new Error(`could not convert string to float: ${pyRepr(value)}`);
    return parsed;
  }
  throw new TypeError(`float() argument must be a string or a real number, not '${typeName(value)}'`);
}

// ---------------------------------------------------------------------------
// Dates. Python accepts five strptime formats; we mirror all five in order.
// ---------------------------------------------------------------------------

const MONTHS: Readonly<Record<string, number>> = {
  jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6,
  jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12,
};

function pad2(value: number): string {
  return value < 10 ? `0${value}` : String(value);
}

function dateError(text: string): Error {
  return new Error(`Unrecognised transaction date: ${pyRepr(text)}`);
}

/** Python's `%b` is case-insensitive and uses the three-letter English names. */
function monthFromAbbr(token: string): number | undefined {
  return MONTHS[token.toLowerCase()];
}

function makeIso(year: number, month: number, day: number, text: string): ISODate {
  const probe = new Date(Date.UTC(year, month - 1, day));
  if (
    probe.getUTCFullYear() !== year ||
    probe.getUTCMonth() !== month - 1 ||
    probe.getUTCDate() !== day
  ) {
    throw dateError(text); // strptime rejects e.g. 31-02-2024
  }
  return `${String(year).padStart(4, "0")}-${pad2(month)}-${pad2(day)}`;
}

/** UTC calendar fields of a Date, so results never depend on the browser zone. */
export function isoFromDate(value: Date): ISODate {
  if (Number.isNaN(value.getTime())) throw dateError(String(value));
  return `${String(value.getUTCFullYear()).padStart(4, "0")}-${pad2(value.getUTCMonth() + 1)}-${pad2(value.getUTCDate())}`;
}

/** `date.today()` uses local calendar fields, like Python. */
export function todayISO(): ISODate {
  const now = new Date();
  return `${String(now.getFullYear()).padStart(4, "0")}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}`;
}

/** `_parse_date`: `%d-%b-%Y`, `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y`, `%d %b %Y`. */
export function parseDate(value: unknown): ISODate {
  if (value instanceof Date) return isoFromDate(value);
  const text = String(value).trim();

  let m = /^(\d{1,2})-([A-Za-z]{3})-(\d{4})$/.exec(text);
  if (m) {
    const month = monthFromAbbr(m[2]);
    if (month !== undefined) return makeIso(Number(m[3]), month, Number(m[1]), text);
  }
  m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(text);
  if (m) return makeIso(Number(m[3]), Number(m[2]), Number(m[1]), text);
  m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(text);
  if (m) return makeIso(Number(m[1]), Number(m[2]), Number(m[3]), text);
  m = /^(\d{1,2})-(\d{1,2})-(\d{4})$/.exec(text);
  if (m) return makeIso(Number(m[3]), Number(m[2]), Number(m[1]), text);
  m = /^(\d{1,2}) ([A-Za-z]{3}) (\d{4})$/.exec(text);
  if (m) {
    const month = monthFromAbbr(m[2]);
    if (month !== undefined) return makeIso(Number(m[3]), month, Number(m[1]), text);
  }
  throw dateError(text);
}

/** Convert an explicit valuation-date option to ISO (Date uses UTC fields). */
export function valuationDateISO(value: ISODate | Date): ISODate {
  return value instanceof Date ? isoFromDate(value) : String(value);
}

// ---------------------------------------------------------------------------
// Names and transaction rows
// ---------------------------------------------------------------------------

/** `_norm`: punctuation/case/space only, matching `re.sub(r"[^a-z0-9]+", ...)`. */
export function normalizeName(text: unknown): string {
  if (!text) return "";
  return String(text).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

const TXN_RULES: ReadonlyArray<readonly [string, TxnKind]> = [
  ["dividend", "dividend_payout"], // refined by the reinvest check below
  ["sip", "sip"],
  ["systematic", "sip"],
  ["switch in", "switch_in"],
  ["switch-out", "switch_out"], // unreachable after '-' -> ' ', kept for parity
  ["switch out", "switch_out"],
  ["redemption", "redemption"],
  ["repurchase", "redemption"],
  ["purchase", "purchase"],
];

const NON_INVESTMENT_TOKENS: readonly string[] = [
  "tax", "tds", "stt", "stamp", "segregation", "reversal", "misc", "unknown",
];

function normalizedTypeText(raw: unknown, strip: boolean): string {
  const value = String(pyTruthy(raw) ? raw : "");
  const lowered = value.toLowerCase().replace(/_/g, " ").replace(/-/g, " ");
  return strip ? lowered.trim() : lowered;
}

/** `_txn_kind`: casparser enum values like "PURCHASE_SIP" / "SWITCH_OUT_MERGER". */
export function txnKind(raw: unknown): TxnKind {
  const text = normalizedTypeText(raw, true);
  if (text.includes("dividend")) {
    if (
      text.includes("reinvest") ||
      text.includes("re-invest") ||
      text.includes("re investment")
    ) {
      return "dividend_reinvest";
    }
    return "dividend_payout";
  }
  if (text.includes("bonus")) return "dividend_reinvest";
  for (const [needle, kind] of TXN_RULES) if (text.includes(needle)) return kind;
  return "purchase"; // safe default; callers can override via manual entries
}

/** `_is_investment_txn`: drop tax / segregation / reversal / misc rows. */
export function isInvestmentTxn(raw: unknown): boolean {
  const text = normalizedTypeText(raw, false);
  return !NON_INVESTMENT_TOKENS.some((token) => text.includes(token));
}

/** `_txn_label`: type, then description, then narration. */
export function txnLabel(raw: unknown): string {
  const d = typeof raw === "object" && raw !== null && !Array.isArray(raw)
    ? (raw as Record<string, unknown>)
    : asRecord(raw);
  return String(firstTruthy(get(d, "type"), get(d, "description"), get(d, "narration"), ""));
}

/** `_to_transaction`: reduce one CAS row to the engine's dated money movement. */
export function toTransaction(raw: unknown): Transaction {
  const d = asRecord(raw);
  const dateValue = firstTruthy(get(d, "date"), get(d, "transaction_date"), get(d, "txn_date"));
  const kind = txnKind(firstTruthy(get(d, "type"), get(d, "description"), get(d, "narration")));
  const units = pyFloat(firstTruthy(get(d, "units"), get(d, "unit"), 0.0));

  const priceRaw = firstTruthy(get(d, "price"), get(d, "nav"));
  const price = isNoneOrEmpty(priceRaw) ? null : pyFloat(priceRaw);

  let amountRaw = get(d, "amount");
  if (isNoneOrEmpty(amountRaw)) amountRaw = units * (price === null ? 0.0 : price);
  const balance = firstTruthy(get(d, "unit_balance"), get(d, "balance"), get(d, "closing_balance"));

  return {
    date: parseDate(dateValue),
    kind,
    units: Math.abs(units),
    amount: Math.abs(pyFloat(amountRaw)),
    price,
    unit_balance: isNoneOrEmpty(balance) ? null : pyFloat(balance),
  };
}

/** `_closing_units`: stated close, else last transaction balance, else tape sum. */
export function closingUnits(
  raw: Record<string, unknown>,
  txns: readonly Transaction[],
): number {
  for (const key of ["closing_balance", "close", "closing_units", "unit_balance"]) {
    const value = get(raw, key);
    if (!isNoneOrEmpty(value)) return Math.abs(pyFloat(value));
  }
  const balances = txns
    .map((t) => t.unit_balance)
    .filter((b): b is number => b !== null);
  if (balances.length > 0) return Math.abs(balances[balances.length - 1]);

  let signed = 0.0;
  for (const t of txns) {
    signed += INFLOW_KINDS.has(t.kind) ? t.units : -t.units;
  }
  return Math.abs(signed);
}

/** `data.get(key) or []`, with a Mapping promoted to a single-element list. */
export function asArrayOrSingleton(value: unknown): unknown[] {
  if (value === null || value === undefined) return [];
  if (Array.isArray(value)) return value;
  if (typeof value === "object") return [value];
  return [];
}

// ---------------------------------------------------------------------------
// Scheme mapper (ISIN first, AMFI next when supplied, alias last)
// ---------------------------------------------------------------------------

function putFirst(map: Map<string, PlanIsinEntry>, key: string, entry: PlanIsinEntry): void {
  if (!map.has(key)) map.set(key, entry); // dict.setdefault
}

/** `_SchemeMapper`: indexes `plan_isins` the same way, first entry wins. */
export class SchemeMapper {
  readonly entries: readonly PlanIsinEntry[];
  private readonly byIsin = new Map<string, PlanIsinEntry>();
  private readonly byAmfi = new Map<string, PlanIsinEntry>();
  private readonly byAlias = new Map<string, PlanIsinEntry>();

  constructor(entries: readonly PlanIsinEntry[]) {
    this.entries = [...entries];
    for (const entry of this.entries) {
      for (const isin of entry.isins ?? []) {
        putFirst(this.byIsin, String(isin).trim().toUpperCase(), entry);
      }
      for (const code of entry.amfi_codes ?? []) {
        putFirst(this.byAmfi, String(code).trim(), entry);
      }
      for (const alias of entry.aliases ?? []) {
        putFirst(this.byAlias, normalizeName(alias), entry);
      }
    }
  }

  match(isin: unknown, name: unknown, amfi?: unknown): PlanIsinEntry | null {
    if (pyTruthy(amfi)) {
      const hit = this.byAmfi.get(String(amfi).trim());
      if (hit !== undefined) return hit;
    }
    if (pyTruthy(isin)) {
      const hit = this.byIsin.get(String(isin).trim().toUpperCase());
      if (hit !== undefined) return hit;
    }
    const key = normalizeName(name);
    if (key) {
      const hit = this.byAlias.get(key);
      if (hit !== undefined) return hit;
    }
    return null;
  }
}

/** `nav_by_id.get(...)`, returning null for a missing key as Python does. */
export function lookupNav(navById: Readonly<Record<string, number>>, schemeId: string): number | null {
  const value = navById[schemeId];
  return value === undefined ? null : value;
}

/** Optional text field: `value or fallback`, normalised to null when empty. */
export function optionalText(value: unknown, fallback: unknown = null): string | null {
  const picked = firstTruthy(value, fallback);
  return isNoneOrEmpty(picked) ? null : String(picked);
}
