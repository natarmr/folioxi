// Port of casparser/parsers/_classify.py. Pure classification helpers.
import type { TransactionData } from "./types";

const DIVIDEND_RE = /(?:div\.|dividend|idcw).*?@\s*Rs\.\s*([\d.]+)(?:\s+per\s+unit)?/i;
const REINVEST_RE = /reinvest/i;
const STP_RE = /\bs\s*t\s*p\b|systematic\s+transfer/i;
const GIFT_FOLIO_RE = /Folio\s+No\s*[:.]\s*(\d+)/i;

export function extractGiftFolio(description: string): string | null {
  const m = GIFT_FOLIO_RE.exec(description || "");
  return m ? m[1] : null;
}

/** returns [type, dividendRate] — mirrors get_transaction_type(). */
export function getTransactionType(
  description: string,
  units: number | null | undefined,
): [string, number | null] {
  const text = description.toLowerCase();
  const div = DIVIDEND_RE.exec(text);
  if (div) {
    const rate = Number.parseFloat(div[1]);
    return [REINVEST_RE.test(text) ? "DIVIDEND_REINVEST" : "DIVIDEND_PAYOUT", Number.isFinite(rate) ? rate : null];
  }
  if (units == null) {
    if (text.includes("stt")) return ["STT_TAX", null];
    if (text.includes("stamp")) return ["STAMP_DUTY_TAX", null];
    if (text.includes("tds")) return ["TDS_TAX", null];
    return ["MISC", null];
  }
  if (units > 0) {
    if (text.includes("gift")) return ["GIFT_IN", null];
    if (text.includes("switch") || STP_RE.test(text)) {
      return [text.includes("merger") ? "SWITCH_IN_MERGER" : "SWITCH_IN", null];
    }
    if (text.includes("segregat")) return ["SEGREGATION", null];
    if (
      text.includes("sip") ||
      text.includes("systematic") ||
      /instal+ment/.test(text) ||
      /sys.+?invest/s.test(text)
    ) {
      return ["PURCHASE_SIP", null];
    }
    return ["PURCHASE", null];
  }
  if (units < 0) {
    if (text.includes("gift")) return ["GIFT_OUT", null];
    if (/reversal|rejection|dishonoured|mismatch|insufficient\s+balance|payment\s+not\s+received/i.test(text)) {
      return ["REVERSAL", null];
    }
    if (text.includes("switch") || STP_RE.test(text)) {
      return [text.includes("merger") ? "SWITCH_OUT_MERGER" : "SWITCH_OUT", null];
    }
    return ["REDEMPTION", null];
  }
  return ["UNKNOWN", null];
}

export function getParsedSchemeName(scheme: string): string {
  return scheme
    .replace(/\((?:formerly|erstwhile).+?\)/is, "")
    .trim()
    .replace(/\((?:Demat|Non-Demat).*/is, "")
    .trim()
    .replace(/\s+/g, " ")
    .trim()
    .replace(/[^a-zA-Z0-9_)]+$/, "")
    .trim();
}

/** casparser's _decimal: Indian commas and cosmetic parentheses. */
export function toDecimal(s: string | null | undefined): number | null {
  if (s == null) return null;
  let text = String(s).trim();
  if (!text) return null;
  const neg = text.startsWith("(") || text.startsWith("-");
  text = text.replace(/^[(-]+/, "").replace(/\)+$/, "").replace(/-/g, "").replace(/,/g, "");
  const value = Number.parseFloat(text);
  if (!Number.isFinite(value)) return null;
  return neg ? -value : value;
}

/** Parse the dd-Mon-yyyy forms a CAS prints into ISO YYYY-MM-DD. */
export function casDate(raw: string): string {
  const months: Record<string, string> = {
    jan: "01", feb: "02", mar: "03", apr: "04", may: "05", jun: "06",
    jul: "07", aug: "08", sep: "09", oct: "10", nov: "11", dec: "12",
  };
  const text = raw.replace(/[-\s]+/g, "-").replace(/^-|-$/g, "").trim();
  const m = /^(\d{1,2})-?([A-Za-z]{3})-?(\d{4})/.exec(text);
  if (!m) return text;
  const month = months[m[2].toLowerCase()] ?? "01";
  return `${m[3]}-${month}-${m[1].padStart(2, "0")}`;
}

export function retypeTransaction(txn: TransactionData): void {
  const [type, rate] = getTransactionType(txn.description, txn.units);
  txn.type = type;
  txn.dividendRate = rate;
  if (type === "GIFT_IN" || type === "GIFT_OUT") txn.giftFolio = extractGiftFolio(txn.description);
}
