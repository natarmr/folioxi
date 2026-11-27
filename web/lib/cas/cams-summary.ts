// Browser port of casparser/parsers/cams_summary.py: column-based CAMS /
// KFintech SUMMARY table reader (one row per scheme, no transaction tape).
//
// PRIVACY: this module never extracts or emits investor name, PAN, email,
// phone, address, folio holder or advisor. Folio numbers are used only as an
// in-memory grouping key; no raw CAS text is logged or returned. The optional
// `debug` argument carries counts only.
//
// Pure: takes positioned lines from `lines.ts`, returns plain numbers / ISO
// date strings. No file IO, no DOM/Node APIs, no new dependencies.

import { casDate, toDecimal } from "./classify";
import type { Line } from "./lines";
import type { CASData, Folio, Scheme } from "./types";

// Counts-only debug surface: no text from the PDF is ever stored here.
export interface CamsSummaryDebug {
  skipped: Record<string, number>;
}

interface Column {
  label: string;
  xLo: number;
  xHi: number;
  alignment: "left" | "right";
}

// ---------------------------------------------------------------------------
// Column anchors (mirrors cams_summary.py module constants)
// ---------------------------------------------------------------------------

const SUMMARY_HEADER_LABELS = new Set([
  "Folio", "No", "No.", "ISIN", "Scheme", "Name", "Cost", "Value",
  "Unit", "Balance", "Closing", "NAV", "Date", "Price", "Market", "Registrar",
]);
const SUMMARY_MIN_HITS = 5;
const HEADER_WINDOW_Y = 15.0;
const XCLUSTER_GAP = 7.0;
const NUMERIC_WIDTH = 42.0;

// (required tokens, optional tokens, canonical label, alignment). Optional
// tokens are kept for parity documentation; Python's matcher only tests the
// required set (noise tokens such as "(INR)" are simply ignored).
type ColumnRule = [Set<string>, Set<string>, string, "left" | "right"];
const COLUMN_RULES: ColumnRule[] = [
  [new Set(["Folio"]), new Set(["No.", "No"]), "Folio", "left"],
  [new Set(["ISIN"]), new Set(), "ISIN", "left"],
  [new Set(["Scheme"]), new Set(["Name"]), "Scheme", "left"],
  [new Set(["Cost"]), new Set(["Value"]), "Cost", "right"],
  [new Set(["Closing", "Balance"]), new Set(["Unit"]), "Balance", "right"],
  [new Set(["Unit", "Balance"]), new Set(), "Balance", "right"],
  [new Set(["NAV", "Date"]), new Set(), "NAVDate", "left"],
  [new Set(["NAV"]), new Set(["Value"]), "NAV", "right"],
  [new Set(["Price"]), new Set(), "NAV", "right"],
  [new Set(["Market"]), new Set(["Value"]), "MarketValue", "right"],
  [new Set(["Registrar"]), new Set(), "Registrar", "left"],
];

const FOLIO_CELL_RE = /^\s*(\d{6,}(?:\s*\/\s*\d+)?)/;
const ISIN_CELL_RE = /(INF[A-Z0-9]{8}\d)/;
const SUMMARY_DATE_RE = /as\s+on\s+(\d{2}-[A-Za-z]{3}-\d{4})/i;
const SCHEME_CELL_RE = /^\s*([\w\s]{2,15}?)\s*-\s*(.+)$/;
const SCHEME_LOOKS_LIKE_DATA = /^\s*[A-Z0-9][\w\s]{1,15}\s*-\s*\S/;
const SUMMARY_TOTAL_RE = /^\s*(?:grand\s+|sub\s+|portfolio\s+)?total\b/i;
const AMC_RE = /^(.+?\s+(?:MF|Mutual\s*Fund|Fund\s*House))$/i;

// ---------------------------------------------------------------------------
// Header detection / cell assignment
// ---------------------------------------------------------------------------

/**
 * cams_summary._words_on_line (not cams_detailed's variant): split on x-gap OR
 * on literal whitespace glyphs, keeping per-token x bounds. Implemented locally
 * rather than reusing lines.ts's `wordsOnLine` because that helper gives every
 * token of a whitespace-split run the same x-range, which would distort this
 * parser's 7pt x-clustering of multi-word KFin headers.
 */
function wordsOnSummaryLine(line: Line, minGap = 1.5): Array<[string, number, number]> {
  const chars = [...line.chars].sort((a, b) => a.x0 - b.x0);
  const words: Array<[string, number, number]> = [];
  let current = "";
  let x0 = 0;
  let x1 = 0;
  for (const ch of chars) {
    if (/\s/.test(ch.text)) {
      if (current) words.push([current, x0, x1]);
      current = "";
      continue;
    }
    if (current && ch.x0 - x1 > minGap) {
      words.push([current, x0, x1]);
      current = "";
    }
    if (!current) x0 = ch.x0;
    current += ch.text;
    x1 = ch.x1;
  }
  if (current) words.push([current, x0, x1]);
  return words;
}

/** `_build_summary_columns`: cluster header words by x, then apply COLUMN_RULES. */
function buildSummaryColumns(words: Array<[string, number, number]>): Column[] {
  const sorted = [...words].sort((a, b) => a[1] - b[1]);
  const clusters: Array<Array<[string, number, number]>> = [];
  let current: Array<[string, number, number]> = [];
  let curMaxX1 = 0;
  for (const word of sorted) {
    if (current.length && word[1] - curMaxX1 > XCLUSTER_GAP) {
      clusters.push(current);
      current = [];
      curMaxX1 = 0;
    }
    current.push(word);
    curMaxX1 = Math.max(curMaxX1, word[2]);
  }
  if (current.length) clusters.push(current);

  const cols: Column[] = [];
  const seen = new Set<string>();
  for (const cluster of clusters) {
    const tokens = new Set(cluster.map((w) => w[0]));
    for (const [required, , label, alignment] of COLUMN_RULES) {
      let all = true;
      for (const token of required) {
        if (!tokens.has(token)) { all = false; break; }
      }
      if (!all || seen.has(label)) continue;
      cols.push({
        label,
        xLo: Math.min(...cluster.map((w) => w[1])),
        xHi: Math.max(...cluster.map((w) => w[2])),
        alignment,
      });
      seen.add(label);
      break;
    }
  }
  return cols.sort((a, b) => a.xLo - b.xLo);
}

/** `detect_summary_columns`: contiguous ~15pt window with >=5 header words. */
function detectSummaryColumns(lines: Line[], startIdx: number): { last: number; columns: Column[] } | null {
  for (let i = startIdx; i < lines.length; i += 1) {
    const window: Line[] = [lines[i]];
    for (let j = i + 1; j < lines.length; j += 1) {
      if (lines[i].baseline - lines[j].baseline > HEADER_WINDOW_Y) break;
      window.push(lines[j]);
    }
    // Explicit lambda: flatMap would pass the array index as `minGap`.
    const words = window.flatMap((ln) => wordsOnSummaryLine(ln));
    const labels = new Set(words.map((w) => w[0]).filter((t) => SUMMARY_HEADER_LABELS.has(t)));
    if (labels.size >= SUMMARY_MIN_HITS && labels.has("Folio") && labels.has("Scheme")) {
      return { last: i + window.length - 1, columns: buildSummaryColumns(words) };
    }
  }
  return null;
}

/** `_summary_column_ranges`: SUMMARY numerics are narrower than DETAILED. */
function summaryColumnRanges(columns: Column[]): Array<[Column, number, number]> {
  const sorted = [...columns].sort((a, b) => (a.xLo + a.xHi) / 2 - (b.xLo + b.xHi) / 2);
  return sorted.map((col, i) => {
    if (col.alignment === "right") return [col, col.xHi - NUMERIC_WIDTH, col.xHi + 3];
    const lo = col.xLo - 3;
    if (i + 1 < sorted.length) {
      const next = sorted[i + 1];
      return [col, lo, next.alignment === "right" ? next.xHi - NUMERIC_WIDTH : next.xLo - 3];
    }
    return [col, lo, Number.POSITIVE_INFINITY];
  });
}

/** `assign_summary_cells`: map every positioned char into one column zone. */
function assignSummaryCells(line: Line, columns: Column[]): Record<string, string> {
  const ranges = summaryColumnRanges(columns);
  const cells: Record<string, typeof line.chars> = {};
  for (const col of columns) cells[col.label] = [];
  for (const ch of line.chars) {
    const mid = (ch.x0 + ch.x1) / 2;
    for (const [col, lo, hi] of ranges) {
      if (lo <= mid && mid < hi) {
        cells[col.label].push(ch);
        break;
      }
    }
  }
  const out: Record<string, string> = {};
  for (const [label, chars] of Object.entries(cells)) {
    if (!chars.length) continue;
    const sorted = [...chars].sort((a, b) => a.x0 - b.x0);
    const heights = sorted.map((c) => c.h).sort((a, b) => a - b);
    const gap = Math.max(1.5, 0.6 * heights[Math.floor(heights.length / 2)]);
    let text = "";
    let prevX1: number | null = null;
    for (const ch of sorted) {
      if (prevX1 !== null && ch.x0 - prevX1 > gap) text += " ";
      text += ch.text;
      prevX1 = ch.x1;
    }
    out[label] = text.trim();
  }
  return out;
}

// ---------------------------------------------------------------------------
// Parsing helpers
// ---------------------------------------------------------------------------

/** dateutil.parse of a SUMMARY NAV-date cell, normalised to ISO. */
function navDateIso(raw: string): string | null {
  const iso = casDate(raw);
  return /^\d{4}-\d{2}-\d{2}$/.test(iso) ? iso : null;
}

// ---------------------------------------------------------------------------
// Main entry point (`parse` in cams_summary.py)
// ---------------------------------------------------------------------------

/**
 * Parse positioned lines from a CAMS / KFintech SUMMARY CAS.
 *
 * SUMMARY statements print one holdings row per scheme and no transaction
 * tape, so every Scheme has `transactions: []` and carries its balance in
 * `open` / `close` / `closeCalculated` and its NAV/value/cost in `valuation`.
 * Investor identity is never read. No raw CAS text is returned in debug data.
 */
export function parseCamsSummary(
  linesByPage: Line[][],
  fileType: "CAMS" | "KFINTECH",
  debug?: CamsSummaryDebug,
): CASData {
  const skip = (reason: string) => {
    if (debug) debug.skipped[reason] = (debug.skipped[reason] ?? 0) + 1;
  };

  let statementDate: string | null = null;
  const folios = new Map<string, Folio>();
  let currentAmc: string | null = null;
  let currentFolio: Folio | null = null;
  let currentScheme: Scheme | null = null;
  let lastColumns: Column[] = [];

  for (const lines of linesByPage) {
    const header = detectSummaryColumns(lines, 0);
    let headerIdx: number;
    let columns: Column[];
    if (header) {
      headerIdx = header.last;
      columns = header.columns;
      lastColumns = columns;
    } else {
      headerIdx = -1;
      columns = lastColumns;
    }

    for (let i = 0; i < lines.length; i += 1) {
      const line = lines[i];
      const text = line.text;

      // Single statement date ("as on 31-Mar-2026") for SUMMARY statements.
      if (statementDate === null) {
        const m = SUMMARY_DATE_RE.exec(text);
        if (m) statementDate = casDate(m[1]);
      }

      // AMC header between groups of folios.
      const amc = AMC_RE.exec(text.trim());
      if (amc) {
        currentAmc = amc[0];
        continue;
      }

      if (!columns.length || i <= headerIdx) {
        skip("no_columns_or_before_header");
        continue;
      }

      const cells = assignSummaryCells(line, columns);
      // A long folio (or a "/0" suffix) can overflow into the ISIN zone; find
      // the ISIN by regex in either cell.
      const isinRaw = (cells.ISIN ?? "").trim();
      const folioRaw = (cells.Folio ?? "").trim();
      const isinMatch = ISIN_CELL_RE.exec(isinRaw) ?? ISIN_CELL_RE.exec(folioRaw);
      const isinCell = isinMatch ? isinMatch[1] : "";
      // A cell without a >=6-digit folio prefix is a disclaimer or a wrapped
      // scheme name, not a main row. Clear it so it is not treated as one.
      const folioMatch = FOLIO_CELL_RE.exec(folioRaw);
      const folioCell = folioMatch ? folioMatch[1].trim() : "";
      const schemeCell = (cells.Scheme ?? "").trim();
      const balanceCell = (cells.Balance ?? "").trim();
      const navDateCell = (cells.NAVDate ?? "").trim();
      const navCell = (cells.NAV ?? "").trim();
      const valueCell = (cells.MarketValue ?? "").trim();
      const costCell = (cells.Cost ?? "").trim();
      const rtaCell = (cells.Registrar ?? "").trim();

      // End of the holdings table: the grand/sub/portfolio-total row drops
      // the current scheme so trailing notes / disclaimers / the vertical
      // watermark cannot be appended to its name as bogus continuations.
      if (!folioCell && (SUMMARY_TOTAL_RE.test(schemeCell) || SUMMARY_TOTAL_RE.test(text.trim()))) {
        currentScheme = null;
        continue;
      }

      // A main row needs BOTH a folio number and a "<RTA_CODE>-<name>" scheme
      // cell — this rejects footer text that lands in the left x-zones.
      const isMain = Boolean(folioCell && schemeCell && SCHEME_LOOKS_LIKE_DATA.test(schemeCell));
      // A genuine wrapped name lands ONLY in the scheme column: every
      // numeric/date/registrar zone must be empty.
      const isContinuation =
        currentScheme !== null &&
        !folioCell &&
        Boolean(schemeCell) &&
        !navDateCell && !balanceCell && !navCell && !valueCell && !costCell;

      if (isMain) {
        const folioNo = folioCell.trim();
        if (!folios.has(folioNo)) {
          folios.set(folioNo, {
            folio: folioNo,
            amc: currentAmc ?? "UNKNOWN",
            schemes: [],
          });
        }
        currentFolio = folios.get(folioNo)!;

        // "D110-DSP ELSS..." -> code=D110, name=DSP ELSS...
        let code = "";
        let name = schemeCell;
        const schemeMatch = SCHEME_CELL_RE.exec(schemeCell);
        if (schemeMatch) {
          code = schemeMatch[1].trim();
          name = schemeMatch[2].trim();
        }

        const balance = toDecimal(balanceCell) ?? 0;
        const nav = toDecimal(navCell) ?? 0;
        const cost = costCell ? toDecimal(costCell) : null;
        const marketValue = toDecimal(valueCell) ?? 0;
        const isin = isinCell || null;
        const navDate = navDateIso(navDateCell) ?? statementDate ?? "1970-01-01";
        const rta = rtaCell || "CAMS";

        // casparser calls isin_search(name, rta, code, isin=isin) here to
        // resolve/correct the ISIN, AMFI code and scheme type. The browser has
        // no casparser_isin database; keep the printed ISIN, leave amfi null
        // and type "N/A" (the engine resolves via plan_isins / aliases).
        currentScheme = {
          scheme: name,
          advisor: null,
          rta,
          rtaCode: code,
          isin,
          amfi: null,
          type: "N/A",
          nominees: [],
          open: balance,
          close: balance,
          closeCalculated: balance,
          valuation: { date: navDate, nav, cost, value: marketValue },
          transactions: [],
        };
        currentFolio.schemes.push(currentScheme);
        continue;
      }

      if (isContinuation && currentScheme) {
        currentScheme.scheme = `${currentScheme.scheme} ${schemeCell}`.trim();
      } else {
        skip(!folioCell ? "no_folio" : "no_scheme_code");
      }
    }
  }

  return {
    statementPeriod: statementDate
      ? { from: statementDate, to: statementDate }
      : { from: "", to: "" },
    folios: [...folios.values()],
    casType: "SUMMARY",
    fileType,
    parseWarnings: [],
  };
}
