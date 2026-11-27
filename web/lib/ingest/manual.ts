// Mirrors `ingest.portfolio_from_manual`: the small no-PDF path. Ported so the
// v2 browser pipeline has one reducer module family, but it never blocks the
// CAMS/CAS path in `cas.ts`.

import { mergeDuplicateSchemes } from "../engine/merge";
import type { ManualEntry, Portfolio, SchemeHolding, Transaction, UnmappedScheme } from "../engine/models";
import type { ReferenceData } from "../engine/reference";
import type { ISODate } from "../engine/dates";

import {
  get,
  hasOwn,
  isNoneOrEmpty,
  lookupNav,
  parseDate,
  pyFloat,
  SchemeMapper,
  todayISO,
  txnKind,
  valuationDateISO,
} from "./core";

const UNMAPPED_REASON = "No matching ISIN or alias in plan_isins.";

export function portfolioFromManual(
  entries: readonly ManualEntry[],
  reference: ReferenceData,
  valuationDate: ISODate | Date | null = null,
): Portfolio {
  const list = [...entries];
  const mapper = new SchemeMapper(reference.plan_isins());
  const prelim = list.map((entry) => ({
    entry,
    match: mapper.match(entry.isin, entry.scheme_name),
  }));
  const navById = reference.latest_nav(
    prelim.filter((p) => p.match !== null).map((p) => p.match!.scheme_id),
  );
  const valuationDateResolved =
    valuationDate !== null && valuationDate !== undefined
      ? valuationDateISO(valuationDate)
      : todayISO();

  const warnings: string[] = [];
  const schemes: SchemeHolding[] = [];
  const unmapped: UnmappedScheme[] = [];

  for (const { entry, match } of prelim) {
    // Python uses `is not None` here (not `or`), so an explicit 0 NAV survives.
    const nav =
      entry.nav !== null && entry.nav !== undefined
        ? entry.nav
        : match !== null
          ? lookupNav(navById, match.scheme_id)
          : null;
    if (nav === null) {
      warnings.push(`No NAV available for ${entry.scheme_name}; value set to zero.`);
    }

    const txns: Transaction[] = [];
    for (const raw of entry.purchases ?? []) {
      const amount = Math.abs(pyFloat(hasOwn(raw, "amount") ? get(raw, "amount") : 0.0));
      let units = pyFloat(hasOwn(raw, "units") ? get(raw, "units") : 0.0);
      const priceRaw = get(raw, "price");
      const price = isNoneOrEmpty(priceRaw) ? null : pyFloat(priceRaw);
      if (price !== null) {
        if (price === 0) throw new Error("float division by zero");
        units = amount / price;
      }
      txns.push({
        date: parseDate(get(raw, "date")),
        kind: txnKind(hasOwn(raw, "kind") ? get(raw, "kind") : "purchase"),
        units,
        amount,
        price,
        unit_balance: null,
      });
    }
    txns.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));

    if (match === null) {
      unmapped.push({
        scheme_name: entry.scheme_name,
        isin: entry.isin ?? null,
        plan: entry.plan ?? null,
        reason: UNMAPPED_REASON,
      });
      continue; // Python emits the NAV warning before this check; order preserved.
    }

    schemes.push({
      scheme_id: match.scheme_id,
      scheme_name: entry.scheme_name,
      isin: entry.isin ?? (match.isins.length > 0 ? match.isins[0] : null),
      plan: entry.plan ?? match.plan,
      option: entry.option ?? match.option,
      is_index: match.is_index,
      transactions: txns,
      closing_units: entry.units,
      nav,
      value: entry.units * (nav === null ? 0.0 : nav),
    });
  }

  return {
    schemes: mergeDuplicateSchemes(schemes),
    unmapped_schemes: unmapped,
    valuation_date: valuationDateResolved,
    source: "manual",
    warnings,
  };
}
