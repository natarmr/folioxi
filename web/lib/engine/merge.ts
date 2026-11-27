// Mirrors `ingest._merge_duplicates`: collapse repeated holdings of the same
// scheme (e.g. two CAS folios) before overlap/concentration are computed.
// Two DIFFERENT scheme_ids with identical holdings stay separate -- that is a
// real duplication the DIV stat should catch.

import type { SchemeHolding } from "./models";

export function mergeDuplicateSchemes(schemes: readonly SchemeHolding[]): SchemeHolding[] {
  const merged = new Map<string, SchemeHolding>();
  for (const scheme of schemes) {
    const key = scheme.scheme_id || scheme.scheme_name;
    const current = merged.get(key);
    if (current) {
      merged.set(key, {
        ...current,
        transactions: [...current.transactions, ...scheme.transactions],
        closing_units: current.closing_units + scheme.closing_units,
        value: current.value + scheme.value,
      });
    } else {
      // Copy so the result never aliases a caller-owned object.
      merged.set(key, { ...scheme, transactions: [...scheme.transactions] });
    }
  }
  return [...merged.values()];
}
