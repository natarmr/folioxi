// Mirrors `ingest.portfolio_from_cas`, `_iter_schemes`, `_build_scheme` and
// `_merge_duplicates` (the last via the already-ported `engine/merge.ts`).
//
// PRIVACY: only public fund identifiers and dated money movements are read from
// the CAS object. Investor, folio, advisor and nominee blocks are never touched.

import { maxDate } from "../engine/dates";
import type { ISODate } from "../engine/dates";
import { mergeDuplicateSchemes } from "../engine/merge";
import type {
  Portfolio,
  SchemeHolding,
  Transaction,
  UnmappedScheme,
} from "../engine/models";
import type { ReferenceData } from "../engine/reference";

import {
  asArrayOrSingleton,
  asRecord,
  closingUnits,
  firstTruthy,
  get,
  hasOwn,
  isInvestmentTxn,
  lookupNav,
  optionalText,
  parseDate,
  SchemeMapper,
  todayISO,
  toTransaction,
  txnLabel,
  valuationDateISO,
} from "./core";
import type { CasIngestOptions } from "./types";

const UNMAPPED_REASON = "No matching ISIN or alias in plan_isins.";

/** `_iter_schemes`: walk data -> folios -> schemes, ignoring all folio metadata. */
export function iterSchemes(casData: unknown): Record<string, unknown>[] {
  const root = asRecord(casData);
  // `_as_dict(root.get("data", root))`: a present-but-null `data` still raises.
  const data = hasOwn(root, "data") ? asRecord(root.data) : root;
  const folios = asArrayOrSingleton(firstTruthy(get(data, "folios"), get(data, "folio")));
  const schemes: Record<string, unknown>[] = [];
  for (const folio of folios) {
    const fdict = asRecord(folio);
    // Deliberately ignore fdict["folio"], advisor and any investor block.
    for (const scheme of asArrayOrSingleton(get(fdict, "schemes"))) {
      schemes.push(asRecord(scheme));
    }
  }
  return schemes;
}

interface PreparedScheme {
  raw: Record<string, unknown>;
  txns: Transaction[];
  units: number;
  entry: ReturnType<SchemeMapper["match"]>;
}

function schemeName(raw: Record<string, unknown>): string {
  return String(firstTruthy(get(raw, "scheme"), get(raw, "scheme_name"), get(raw, "name"), "Unknown scheme"));
}

/** `_build_scheme`: map, look up NAV once per scheme id, and report misses. */
function buildScheme(args: {
  rawName: string;
  rawIsin: unknown;
  plan: unknown;
  option: unknown;
  transactions: readonly Transaction[];
  closingUnits: number;
  mapper: SchemeMapper;
  navById: Readonly<Record<string, number>>;
  warnings: string[];
}): { scheme: SchemeHolding | null; missed: UnmappedScheme | null } {
  // Python recomputes match() here; the mapper is immutable, so this is stable.
  const entry = args.mapper.match(args.rawIsin, args.rawName);
  if (entry === null) {
    return {
      scheme: null,
      missed: {
        scheme_name: args.rawName,
        isin: optionalText(args.rawIsin),
        plan: optionalText(args.plan),
        reason: UNMAPPED_REASON,
      },
    };
  }

  const nav = lookupNav(args.navById, entry.scheme_id);
  if (nav === null) {
    args.warnings.push(`No latest NAV for mapped scheme ${entry.scheme_id}; value set to zero.`);
  }
  const isin = optionalText(args.rawIsin, entry.isins.length > 0 ? entry.isins[0] : null);
  const scheme: SchemeHolding = {
    scheme_id: entry.scheme_id,
    scheme_name: args.rawName,
    isin,
    plan: optionalText(args.plan, entry.plan),
    option: optionalText(args.option, entry.option),
    is_index: entry.is_index,
    transactions: [...args.transactions],
    closing_units: args.closingUnits,
    nav,
    value: args.closingUnits * (nav === null ? 0.0 : nav),
  };
  return { scheme, missed: null };
}

function resolveValuationDate(options: CasIngestOptions): ISODate | null {
  const raw = options.valuationDate ?? options.valuation_date ?? null;
  if (raw === null || raw === undefined) return null;
  return valuationDateISO(raw);
}

/**
 * Public v2 entry point: reduce a browser-parsed CAMS/KFintech CAS object to
 * the PII-free `Portfolio` consumed by `analyze`.
 */
export function casDataToPortfolio(
  casData: unknown,
  reference: ReferenceData,
  options: CasIngestOptions = {},
): Portfolio {
  return portfolioFromCas(casData, reference, resolveValuationDate(options));
}

/** Python-name alias of `casDataToPortfolio` for anyone porting call sites. */
export function portfolioFromCas(
  casData: unknown,
  reference: ReferenceData,
  valuationDate: ISODate | Date | null = null,
): Portfolio {
  const mapper = new SchemeMapper(reference.plan_isins());
  const rawSchemes = iterSchemes(casData);

  // First pass: map everything so NAV can be requested once for all scheme ids.
  const prepared: PreparedScheme[] = [];
  for (const raw of rawSchemes) {
    const name = schemeName(raw);
    const isin = firstTruthy(get(raw, "isin"), get(raw, "scheme_isin"));
    const plan = firstTruthy(get(raw, "plan"), get(raw, "plan_type"));

    const txns: Transaction[] = [];
    for (const t of asArrayOrSingleton(get(raw, "transactions"))) {
      if (isInvestmentTxn(txnLabel(t))) txns.push(toTransaction(t));
    }
    txns.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));

    prepared.push({
      raw,
      txns,
      units: closingUnits(raw, txns),
      entry: mapper.match(isin, name),
    });
  }

  const mappedIds = prepared
    .filter((p): p is PreparedScheme & { entry: NonNullable<PreparedScheme["entry"]> } => p.entry !== null)
    .map((p) => p.entry.scheme_id);
  const navById = reference.latest_nav(mappedIds);

  const valuationDateResolved =
    valuationDate !== null && valuationDate !== undefined
      ? valuationDateISO(valuationDate)
      : (maxDate(prepared.flatMap((p) => p.txns.map((t) => t.date))) ?? todayISO());

  const warnings: string[] = [];
  const schemes: SchemeHolding[] = [];
  const unmapped: UnmappedScheme[] = [];

  for (const p of prepared) {
    const name = schemeName(p.raw);
    const isin = firstTruthy(get(p.raw, "isin"), get(p.raw, "scheme_isin"));
    const plan = firstTruthy(get(p.raw, "plan"), get(p.raw, "plan_type"));

    if (p.entry === null) {
      unmapped.push({
        scheme_name: name,
        isin: optionalText(isin),
        plan: optionalText(plan),
        reason: UNMAPPED_REASON,
      });
      continue;
    }

    const built = buildScheme({
      rawName: name,
      rawIsin: isin,
      plan,
      option: get(p.raw, "option"),
      transactions: p.txns,
      closingUnits: p.units,
      mapper,
      navById,
      warnings,
    });
    if (built.scheme !== null) schemes.push(built.scheme);
    if (built.missed !== null) unmapped.push(built.missed);
  }

  return {
    schemes: mergeDuplicateSchemes(schemes),
    unmapped_schemes: unmapped,
    valuation_date: valuationDateResolved,
    source: "cas",
    warnings,
  };
}

// Re-exported so callers can catch the same message Python raises on a bad date.
export { parseDate as parseCasDate };
