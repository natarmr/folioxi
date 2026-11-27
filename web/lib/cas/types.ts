// Reduced, PII-free CAS shapes. Investor identity is deliberately absent:
// the browser parser never reads name / PAN / email / phone / address / folio
// holder into these objects. Only public scheme identifiers and dated money
// movements survive into the engine's Portfolio.

export type FileType = "CAMS" | "KFINTECH" | "NSDL" | "CDSL" | "UNKNOWN";
export type CasType = "DETAILED" | "SUMMARY" | "UNKNOWN";

export interface StatementPeriod {
  from: string;
  to: string;
}

export interface TransactionData {
  date: string; // ISO YYYY-MM-DD
  description: string;
  amount: number | null;
  units: number | null;
  nav: number | null;
  balance: number | null;
  type: string;
  dividendRate: number | null;
  giftFolio: string | null;
}

export interface SchemeValuation {
  date: string;
  nav: number;
  cost: number | null;
  value: number;
}

export interface Scheme {
  scheme: string;
  advisor: string | null;
  rta: string;
  rtaCode: string;
  type: string;
  isin: string | null;
  amfi: string | null;
  nominees: string[];
  open: number;
  close: number;
  closeCalculated: number;
  valuation: SchemeValuation;
  transactions: TransactionData[];
}

export interface Folio {
  folio: string;
  amc: string;
  schemes: Scheme[];
}

export interface CASData {
  statementPeriod: StatementPeriod;
  folios: Folio[];
  casType: CasType;
  fileType: FileType;
  parseWarnings: string[];
}
