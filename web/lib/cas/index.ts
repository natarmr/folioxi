// Browser-only CAS intake: pdf.js bytes -> positioned lines -> CAMS parser.
// The PDF and its password stay in memory; nothing is uploaded or persisted.
import { getDocument, GlobalWorkerOptions } from "pdfjs-dist";

// Served as a static asset from web/public so the browser never needs a build
// step or an external worker URL.
GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";
import { parseCamsDetailed } from "./cams";
import { parseCdsl, type CdslCASData } from "./cdsl";
import { linesFromItems, type PdfTextItem } from "./lines";
import type { CASData, FileType } from "./types";

export * from "./types";
export type { CdslCASData } from "./cdsl";
export { parseCamsDetailed } from "./cams";
export { linesFromItems, wordsOnLine } from "./lines";
export { getTransactionType, getParsedSchemeName, toDecimal, casDate } from "./classify";

const CAS_HEADING = /consolidated\s+account\s+(statement|summary)/i;

export function detectFileType(text: string): FileType {
  if (text.includes("CAMSCASWS")) return "CAMS";
  if (text.includes("KFINCASWS")) return "KFINTECH";
  if (text.includes("NSDL Consolidated Account Statement") || text.includes("About NSDL")) return "NSDL";
  if (text.includes("Central Depository Services (India) Limited")) return "CDSL";
  return "UNKNOWN";
}

export function detectCasType(text: string): "DETAILED" | "SUMMARY" | "UNKNOWN" {
  const m = CAS_HEADING.exec(text);
  const kind = m?.[1]?.toLowerCase();
  if (kind === "statement") return "DETAILED";
  if (kind === "summary") return "SUMMARY";
  return "UNKNOWN";
}

/**
 * Parse a CAS entirely in the browser. `bytes` is the File's ArrayBuffer and
 * `password` is the value the visitor typed into the page; neither is stored,
 * logged or sent anywhere.
 */
export async function parseCasPdf(bytes: Uint8Array, password: string): Promise<CASData | CdslCASData> {
  const pdf = await getDocument({ data: bytes, password, useSystemFonts: true }).promise;
  const pages: ReturnType<typeof linesFromItems>[] = [];
  let sample = "";
  for (let pageNo = 1; pageNo <= pdf.numPages; pageNo += 1) {
    const page = await pdf.getPage(pageNo);
    const content = await page.getTextContent();
    const items = content.items as PdfTextItem[];
    pages.push(linesFromItems(items, pageNo));
    if (pageNo <= 2) {
      sample += `${items.map((item) => item.str).join("\n")}\n`;
    }
  }
  // pdf.js v6 proxies expose cleanup() rather than destroy() in some builds.
  if (typeof (pdf as { cleanup?: () => Promise<void> }).cleanup === "function") {
    await (pdf as { cleanup: () => Promise<void> }).cleanup();
  }

  const fileType = detectFileType(sample);
  if (fileType === "CDSL" || fileType === "NSDL") {
    const cdsl = parseCdsl(pages, fileType);
    // Until block reconstruction is verified against a real CDSL statement,
    // refuse to show a misleading "No Open Holdings" card.
    if (!cdsl.accounts.some((account) => account.mutual_funds.length > 0)) {
      throw new Error("This CDSL statement could not be read in the browser yet.");
    }
    return cdsl;
  }
  if (fileType !== "CAMS" && fileType !== "KFINTECH") {
    throw new Error("Only CAMS / KFintech / CDSL statements are supported in this release.");
  }
  const casType = detectCasType(sample);
  if (casType !== "DETAILED") {
    throw new Error("This statement is not a detailed CAS; a summary has no transaction tape.");
  }
  return parseCamsDetailed(pages, fileType);
}
