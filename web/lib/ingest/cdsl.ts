// Mirrors `ingest.portfolio_from_cdsl_cas`: a holdings-only CDSL/NSDL CAS.
// No transaction tape means RET/DSC stay unavailable; that is stated in a
// warning rather than invented. Equity/bond rows are counted, never mixed in.

import { mergeDuplicateSchemes } from "../engine/merge";
import type { Portfolio, SchemeHolding, UnmappedScheme } from "../engine/models";
import type { ReferenceData } from "../engine/reference";
import type { ISODate } from "../engine/dates";

import {
  asArrayOrSingleton,
  asRecord,
  firstTruthy,
  get,
  hasOwn,
  isNoneOrEmpty,
  lookupNav,
  SchemeMapper,
  todayISO,
  valuationDateISO,
} from "./core";

const UNMAPPED_REASON = "No matching AMFI code, ISIN or alias in plan_isins.";

/** Number of rows Python's `len(x or [])` would report for this CAS field. */
function rowCount(value: unknown): number {
  if (value === null || value === undefined) return 0;
  if (Array.isArray(value)) return value.length;
  if (typeof value === "object") return 1; // tolerate a single-row object
  return 0;
}

/** Python `float(...)`, but the caller deliberately swallows conversion errors. */
function safeFloat(value: unknown): number | null {
  if (isNoneOrEmpty(value)) return null;
  if (typeof value === "number") return Number.isNaN(value) ? null : value;
  if (typeof value === "string") {
    const parsed = Number(value.trim());
    return Number.isNaN(parsed) ? null : parsed;
  }
  return null;
}

export function portfolioFromCdslCas(
  casData: unknown,
  reference: ReferenceData,
  valuationDate: ISODate | Date | null = null,
): Portfolio {
  const root = asRecord(casData);
  const data = hasOwn(root, "data") ? asRecord(root.data) : root;
  const accounts = asArrayOrSingleton(firstTruthy(get(data, "accounts")));

  const funds: Record<string, unknown>[] = [];
  let ignoredEquities = 0;
  let ignoredBonds = 0;
  for (const account of accounts) {
    const acc = asRecord(account);
    ignoredEquities += rowCount(get(acc, "equities"));
    ignoredBonds += rowCount(get(acc, "bonds"));
    for (const raw of asArrayOrSingleton(get(acc, "mutual_funds"))) {
      funds.push(asRecord(raw));
    }
  }

  const mapper = new SchemeMapper(reference.plan_isins());
  const prepared: Array<{
    raw: Record<string, unknown>;
    units: number;
    casNav: number | null;
    entry: ReturnType<SchemeMapper["match"]>;
  }> = [];

  for (const raw of funds) {
    const isin = get(raw, "isin");
    const amfi = get(raw, "amfi");
    const name = String(firstTruthy(get(raw, "name"), "Unknown scheme"));
    const entry = mapper.match(
      isin !== null && isin !== undefined ? String(isin) : null,
      name,
      amfi !== null && amfi !== undefined ? String(amfi) : null,
    );
    // Python catches TypeError/ValueError here and falls back to zero.
    const parsedUnits = safeFloat(firstTruthy(get(raw, "balance"), 0.0));
    const units = Math.abs(parsedUnits ?? 0.0);
    const casNav = safeFloat(get(raw, "nav"));
    prepared.push({ raw, units, casNav, entry });
  }

  const mappedIds = prepared
    .filter((p): p is typeof p & { entry: NonNullable<typeof p.entry> } => p.entry !== null)
    .map((p) => p.entry.scheme_id);
  const navById = reference.latest_nav(mappedIds);
  const valuationDateResolved =
    valuationDate !== null && valuationDate !== undefined
      ? valuationDateISO(valuationDate)
      : todayISO();

  const warnings: string[] = [];
  if (ignoredEquities) {
    warnings.push(`${ignoredEquities} demat equity position(s) ignored: out of v1 scope.`);
  }
  if (ignoredBonds) {
    warnings.push(`${ignoredBonds} bond position(s) ignored: out of v1 scope.`);
  }
  if (funds.length) {
    warnings.push(
      "CDSL/NSDL holdings CAS has no transaction tape: RET and DSC are " +
        "unavailable. Smallest data addition: a CAMS/KFintech CAS with " +
        "dated transactions.",
    );
  }

  const schemes: SchemeHolding[] = [];
  const unmapped: UnmappedScheme[] = [];
  for (const p of prepared) {
    const name = String(firstTruthy(get(p.raw, "name"), "Unknown scheme"));
    const isin = get(p.raw, "isin");
    const amfi = get(p.raw, "amfi");
    if (p.entry === null) {
      unmapped.push({
        scheme_name: name,
        isin: isin !== null && isin !== undefined ? String(isin) : null,
        plan: null,
        reason: UNMAPPED_REASON,
      });
      continue;
    }
    // Python: `nav_by_id.get(id) or cas_nav` -- a stored 0.0 falls through.
    const referenceNav = lookupNav(navById, p.entry.scheme_id);
    const nav = referenceNav !== null && referenceNav !== 0 ? referenceNav : p.casNav;
    if (nav === null) {
      warnings.push(`No NAV for mapped scheme ${p.entry.scheme_id}; value set to zero.`);
    }
    schemes.push({
      scheme_id: p.entry.scheme_id,
      scheme_name: name,
      isin:
        isin !== null && isin !== undefined
          ? String(isin)
          : (p.entry.isins.length > 0 ? p.entry.isins[0] : null),
      plan: p.entry.plan,
      option: p.entry.option,
      is_index: p.entry.is_index,
      transactions: [],
      closing_units: p.units,
      nav,
      value: p.units * (nav === null ? 0.0 : nav),
    });
  }

  return {
    schemes: mergeDuplicateSchemes(schemes),
    unmapped_schemes: unmapped,
    valuation_date: valuationDateResolved,
    source: "cdsl",
    warnings,
  };
}
