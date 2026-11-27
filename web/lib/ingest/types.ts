// Permissive shapes for the *already-parsed* CAS object (casparser output).
// Nothing here is read from disk or parsed from a PDF: v2 parses the PDF in the
// browser and hands the resulting plain object to `casDataToPortfolio`.
//
// PRIVACY: the real casparser object also carries investor name/PAN/email/phone/
// address, folio numbers, advisor and nominee blocks. They are intentionally
// absent from these types so they cannot accidentally reach the Portfolio.

import type { ISODate } from "../engine/dates";

/** One transaction row in a CAMS/KFintech CAS scheme. */
export interface CasTransactionRow {
  date?: unknown;
  transaction_date?: unknown;
  txn_date?: unknown;
  type?: unknown;
  description?: unknown;
  narration?: unknown;
  units?: unknown;
  unit?: unknown;
  price?: unknown;
  nav?: unknown;
  amount?: unknown;
  unit_balance?: unknown;
  balance?: unknown;
  closing_balance?: unknown;
  [key: string]: unknown;
}

/** One scheme row inside a folio. */
export interface CasSchemeRow {
  scheme?: unknown;
  scheme_name?: unknown;
  name?: unknown;
  isin?: unknown;
  scheme_isin?: unknown;
  plan?: unknown;
  plan_type?: unknown;
  option?: unknown;
  transactions?: readonly CasTransactionRow[] | CasTransactionRow | null;
  [key: string]: unknown;
}

/** One folio. `folio`, advisor and investor fields are deliberately not used. */
export interface CasFolioRow {
  folio?: unknown;
  schemes?: readonly CasSchemeRow[] | CasSchemeRow | null;
  [key: string]: unknown;
}

/**
 * Shape of `casparser.CASData` as consumed by the reducer. `data` may wrap the
 * payload (casparser pydantic model) or be absent (plain dict). Statement period
 * and parse warnings are accepted but IGNORED, exactly as in Python's
 * `portfolio_from_cas` -- they never alter the valuation date or warnings.
 */
export interface CasData {
  data?: CasData | null;
  folios?: readonly CasFolioRow[] | CasFolioRow | null;
  folio?: readonly CasFolioRow[] | CasFolioRow | null;
  [key: string]: unknown;
}

/** One mutual-fund row in a CDSL/NSDL holdings CAS. */
export interface CasMutualFundRow {
  isin?: unknown;
  amfi?: unknown;
  name?: unknown;
  balance?: unknown;
  nav?: unknown;
  [key: string]: unknown;
}

export interface CasAccountRow {
  equities?: readonly unknown[] | null;
  bonds?: readonly unknown[] | null;
  mutual_funds?: readonly CasMutualFundRow[] | CasMutualFundRow | null;
  [key: string]: unknown;
}

export interface CdslCasData {
  data?: CdslCasData | null;
  accounts?: readonly CasAccountRow[] | CasAccountRow | null;
  [key: string]: unknown;
}

/** Options for `casDataToPortfolio`. Python's only option is `valuation_date`. */
export interface CasIngestOptions {
  /** ISO date string or Date. Defaults to the latest transaction date, then today. */
  valuationDate?: ISODate | Date | null;
  /** snake_case spelling accepted for parity with the Python keyword argument. */
  valuation_date?: ISODate | Date | null;
}
