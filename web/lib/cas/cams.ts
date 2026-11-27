// Port of casparser/parsers/cams_detailed.py: column-based CAMS / KFintech
// DETAILED table reader. Pure — takes positioned lines, returns a PII-free
// CASData-lite object. Investor/folio-holder identity is never extracted.

import { casDate, getParsedSchemeName, retypeTransaction, toDecimal } from "./classify";
import { wordsOnLine, type Line } from "./lines";
import type { CASData, FileType, Folio, Scheme, StatementPeriod, TransactionData } from "./types";

const TXN_HEADER_LABELS = new Set(["Date", "Transaction", "Amount", "Units", "Price", "Unit", "Balance", "NAV"]);
const TXN_MIN_HITS = 4;
const HEADER_WINDOW_Y = 15.0;
const NUMERIC_ZONE_WIDTH = 55.0;
const CONTINUATION_MAX_GAP = 10.0;
const ALIGN: Record<string, "left" | "right"> = {
  Date: "left",
  Transaction: "left",
  Amount: "right",
  Units: "right",
  Price: "right",
  "Unit Balance": "right",
  NAV: "right",
};

const FOLIO_LINE_RE = /Folio\s+No\s*:\s*(\d+(?:\s*\/\s*\d+)?)/i;
const INLINE_ISIN_RE = /[-\s]*ISIN\s*:\s*([A-Z0-9]+)/i;
const INLINE_ADVISOR_RE = /[-\s]*\(\s*Advisor\s*:\s*([^)]+?)\)/i;
const SCHEME_HEAD_RTA_RE = /Registrar\s*:\s*(\S+)/i;
const FULL_ISIN_RE = /^INF[0-9A-Z]{8}\d$/;
const ISIN_ANYWHERE_RE = /\bINF[0-9A-Z]{8}\d\b/;
const RTA_TOKEN_RE = /\b(CAMS|KFINTECH|KFIN|KARVY)\b/i;
const OPEN_BAL_RE = /Opening\s+Unit\s+Balance\s*:?\s*([\d,.]+)/i;
const CLOSE_BAL_RE = /Closing\s+Unit\s+Balance\s*:?\s*([\d,.]+)/i;
const NAV_RE = /NAV\s+on\s+(\d{2}-[A-Za-z]{3}-\d{4})\s*:\s*INR\s*([\d,.]+)/i;
const VALUATION_RE = /(?:Valuation|Market\s+Value)\s+on\s+(\d{2}-[A-Za-z]{3}-\d{4})\s*:\s*INR\s*([\d,.]+)/i;
const COST_VALUE_RE = /Total\s+Cost\s+Value\s*:?\s*([\d,.]+)/i;
const STMT_PERIOD_RE = /(\d{2}-[A-Za-z]{3}-\d{4})\s+To\s+(\d{2}-[A-Za-z]{3}-\d{4})/i;
const AMC_RE = /^(.+?\s+(?:MF|Mutual\s*Fund|Fund\s*House))$/i;
const DATE_CELL_RE = /^\s*(\d{1,2}[-\s]*[A-Za-z]{3}[-\s]*\d{4})/;
const HEADER_MARKER_RE = /Registrar\s*:|Advisor\s*:|ISIN\s*:|Nominee\s+\d|\bARN-?\d+\b|\bINA\d+\b/i;
const SCHEME_CODE_RE = /^\s*(?=[A-Z0-9 ]{0,40}[A-Z])[A-Z0-9]+(?: [A-Z0-9]+)*-/i;
const TRAILING_MARKER_RE = /(Registrar\s*:|Advisor\s*:|ISIN\s*:|\(\s*Advisor\s*:)\s*$/i;
const NAME_EXCISE_ISIN_RE = /[-\s]*ISIN\s*:\s*INF[A-Z0-9]*/i;
const NAME_TERMINATOR_RE = /\(\s*Advisor\s*:|Registrar\s*:?|Nominee\s+\d|\bARN-?\d+\b|\bINA\d+\b|\b(?:CAMS|KFINTECH|KFIN|KARVY)\b/i;
const ADVISOR_CODE_RE = /\b(ARN-?\d+|INA\d+)\b/i;
const HOLDER_NAME_CHARS_RE = /^[A-Z][A-Za-z .'&-]*$/;

interface Column {
  label: string;
  xLo: number;
  xHi: number;
  alignment: "left" | "right";
}

function buildColumns(words: Array<[string, number, number]>): Column[] {
  const cols: Column[] = [];
  for (const [text, x0, x1] of words) {
    if (text === "Unit" && words.some((w) => w[0] === "Balance")) {
      const pair = words.find(
        (w) => w[0] === "Balance" && Math.abs((w[1] + w[2]) / 2 - (x0 + x1) / 2) < 30,
      );
      if (pair) cols.push({ label: "Unit Balance", xLo: Math.min(x0, pair[1]), xHi: Math.max(x1, pair[2]), alignment: "right" });
    } else if (text in ALIGN && text !== "Unit" && text !== "Balance") {
      cols.push({ label: text, xLo: x0, xHi: x1, alignment: ALIGN[text] });
    }
  }
  return cols.sort((a, b) => a.xLo - b.xLo);
}

export function detectTxnColumns(lines: Line[], startIdx: number): { first: number; last: number; columns: Column[] } | null {
  for (let i = startIdx; i < lines.length; i += 1) {
    const window = [lines[i]];
    for (let j = i + 1; j < lines.length; j += 1) {
      if (lines[i].baseline - lines[j].baseline > HEADER_WINDOW_Y) break;
      window.push(lines[j]);
    }
    // flatMap would pass the array index as wordsOnLine's minGap argument.
    const allWords = window.flatMap((line) => wordsOnLine(line));
    const labels = new Set(allWords.filter((w) => TXN_HEADER_LABELS.has(w[0])).map((w) => w[0]));
    if (labels.size < TXN_MIN_HITS) continue;
    return { first: i, last: i + window.length - 1, columns: buildColumns(allWords) };
  }
  return null;
}

function columnRanges(columns: Column[]): Array<[Column, number, number]> {
  const sorted = [...columns].sort((a, b) => (a.xLo + a.xHi) / 2 - (b.xLo + b.xHi) / 2);
  return sorted.map((col, i) => {
    if (col.alignment === "right") return [col, col.xHi - NUMERIC_ZONE_WIDTH, col.xHi + 3];
    const lo = col.xLo - 3;
    if (i + 1 < sorted.length) {
      const next = sorted[i + 1];
      return [col, lo, next.alignment === "right" ? next.xHi - NUMERIC_ZONE_WIDTH : next.xLo - 3];
    }
    return [col, lo, Number.POSITIVE_INFINITY];
  });
}

function assignCells(line: Line, columns: Column[]): Record<string, string> {
  const ranges = columnRanges(columns);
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

function isHeaderLine(text: string): boolean {
  return HEADER_MARKER_RE.test(text) || RTA_TOKEN_RE.test(text) || SCHEME_CODE_RE.test(text);
}

function looksLikeHolderName(text: string): boolean {
  const t = text.trim().replace(/\s+/g, " ");
  const words = t.split(" ");
  if (words.length < 2 || words.length > 8 || t.length > 80) return false;
  if (!HOLDER_NAME_CHARS_RE.test(t)) return false;
  if (!words.every((w) => w === "&" || /^[A-Z]/.test(w))) return false;
  if (words.filter((w) => TXN_HEADER_LABELS.has(w)).length >= TXN_MIN_HITS) return false;
  return !isHeaderLine(t);
}

function expectsContinuation(text: string): boolean {
  if (TRAILING_MARKER_RE.test(text.trim())) return true;
  const adv = /\(\s*Advisor\s*:/i.exec(text);
  return Boolean(adv && !text.slice(adv.index + adv[0].length).includes(")"));
}

function headerMemberIndices(lines: string[]): number[] {
  const out: number[] = [];
  let forced = false;
  for (let i = 0; i < lines.length; i += 1) {
    if (forced || isHeaderLine(lines[i])) {
      out.push(i);
      forced = expectsContinuation(lines[i]);
    } else {
      forced = false;
    }
  }
  return out;
}

function regionCandidate(buf: string[]) {
  const lines = buf.map((s) => s.trim()).filter(Boolean);
  if (!lines.length) return null;
  const schemeIdx = lines.findIndex((line) => SCHEME_CODE_RE.test(line) && line.split("-")[0].trim().toUpperCase() !== "ARN");
  if (schemeIdx < 0) return null;
  const members = headerMemberIndices(lines);
  const headerText = members.map((k) => lines[k]).join(" ");
  if (!headerText.includes("Registrar")) return null;
  return { lines, schemeIdx, members, headerText };
}

function emptyValuation(date: string) {
  return { date, nav: 0, cost: null, value: 0 };
}

function buildScheme(buf: string[], period: StatementPeriod | null): Scheme | null {
  const candidate = regionCandidate(buf);
  if (!candidate) return null;
  const { lines, schemeIdx, members, headerText } = candidate;
  const [codeRaw, ...rest] = lines[schemeIdx].split("-");
  const code = codeRaw.trim();
  const schemeRest = lines[schemeIdx].slice(lines[schemeIdx].indexOf("-") + 1);
  let nameText = [schemeRest, ...members.filter((k) => k > schemeIdx).map((k) => lines[k])].join(" ");
  nameText = nameText.replace(INLINE_ADVISOR_RE, "").replace(NAME_EXCISE_ISIN_RE, "");
  const cut = NAME_TERMINATOR_RE.exec(nameText);
  const name = getParsedSchemeName(cut ? nameText.slice(0, cut.index) : nameText);

  let isin = INLINE_ISIN_RE.exec(headerText)?.[1]?.trim() ?? null;
  if (!isin || !FULL_ISIN_RE.test(isin)) isin = ISIN_ANYWHERE_RE.exec(headerText)?.[0] ?? null;
  let advisor = INLINE_ADVISOR_RE.exec(headerText)?.[1]?.trim() ?? null;
  if (advisor) advisor = ADVISOR_CODE_RE.exec(advisor)?.[1] ?? advisor;
  const rta = RTA_TOKEN_RE.exec(headerText)?.[1]?.toUpperCase() ?? SCHEME_HEAD_RTA_RE.exec(headerText)?.[1]?.trim() ?? "CAMS";

  return {
    scheme: name,
    advisor,
    rta,
    rtaCode: code,
    isin,
    amfi: null, // casparser_isin is not available in-browser; plan_isins resolves ISIN/name
    type: "N/A",
    nominees: [],
    open: 0,
    close: 0,
    closeCalculated: 0,
    valuation: emptyValuation(period?.to ?? "1970-01-01"),
    transactions: [],
  };
}

function abandonedWarning(buf: string[], where: string): string | null {
  const candidate = regionCandidate(buf);
  if (!candidate) return null;
  const snippet = candidate.lines.slice(0, 2).join(" / ").slice(0, 120);
  return `unparseable scheme header region at ${where}: ${JSON.stringify(snippet)}`;
}

function continuationText(cells: Record<string, string>): string | null {
  const filled = Object.entries(cells).filter(([, v]) => v.trim()).map(([k]) => k);
  if (filled.length !== 1 || filled[0] !== "Transaction") return null;
  return cells.Transaction.trim() || null;
}

function applyBalanceSignFix(scheme: Scheme): void {
  const tol = 0.005;
  let previous = scheme.open ?? 0;
  for (const txn of scheme.transactions) {
    if (txn.units == null || txn.balance == null) continue;
    if (Math.abs(previous + txn.units - txn.balance) <= tol) {
      previous = txn.balance;
      continue;
    }
    if (Math.abs(previous - txn.units - txn.balance) <= tol) {
      txn.units = -txn.units;
      if (txn.amount != null) txn.amount = -txn.amount;
      retypeTransaction(txn);
    }
    previous = txn.balance;
  }
  scheme.closeCalculated = scheme.transactions.reduce((sum, t) => sum + (t.units ?? 0), scheme.open ?? 0);
  // pdf.js does not expose the "Closing Unit Balance" footer atom on every
  // template even though PDFium does. The statement prints the same running
  // balance on the last transaction row, so use it as a faithful fallback.
  if (scheme.close === 0 && scheme.transactions.length) {
    const last = [...scheme.transactions].reverse().find((t) => t.balance != null);
    if (last && last.balance != null) scheme.close = last.balance;
  }
}

function reconcileBalances(scheme: Scheme): string[] {
  const tol = 0.005;
  const warnings: string[] = [];
  const label = `${JSON.stringify(scheme.scheme)} [${scheme.rtaCode}]`;
  let running = scheme.open ?? 0;
  for (const txn of scheme.transactions) {
    if (txn.units != null) running += txn.units;
    if (txn.balance == null) continue;
    if (Math.abs(running - txn.balance) > tol) {
      warnings.push(
        `${label}: unit-balance discontinuity at ${txn.date} (${txn.type}) — computed ${running} but statement printed ${txn.balance} (Δ=${running - txn.balance}); a transaction row may be missing or mis-parsed`,
      );
      running = txn.balance;
    }
  }
  if (scheme.close != null && Math.abs(running - scheme.close) > tol) {
    warnings.push(
      `${label}: closing unit balance mismatch — computed ${running} but statement printed ${scheme.close} (Δ=${running - scheme.close}); a transaction row may be missing or mis-parsed`,
    );
  }
  return warnings;
}

/** Parse positioned lines from a CAMS / KFintech DETAILED statement. */
export function parseCamsDetailed(
  linesByPage: Line[][],
  fileType: FileType,
  debug?: { skipped: Record<string, number>; examples?: Record<string, unknown> },
): CASData {
  const skip = (reason: string) => {
    if (debug) debug.skipped[reason] = (debug.skipped[reason] ?? 0) + 1;
  };
  let period: StatementPeriod | null = null;
  const folios = new Map<string, Folio>();
  let currentAmc: string | null = null;
  let currentFolio: Folio | null = null;
  let currentScheme: Scheme | null = null;
  let lastColumns: Column[] = [];
  let headerBuf: string[] = [];
  let headerActive = false;
  let holderNameLinesLeft = 0;
  const parseWarnings: string[] = [];

  for (const rawLines of linesByPage) {
    // pdf.js sometimes splits a table row into a bare-date atom and a
    // description/number atom ~2pt apart. PDFium clusters them into one line.
    // Merge only that narrow case; a global wider y tolerance would also
    // swallow the "NAV on ..." footer lines into fake transactions.
    const lines: Line[] = [];
    for (const line of rawLines) {
      const previous = lines[lines.length - 1];
      const splitDate = Boolean(previous && /^\s*\d{1,2}-\w{3}-\d{4}\s*$/.test(previous.text));
      const splitDescription = Boolean(
        previous &&
        /^\s*\d{1,2}-\w{3}-\d{4}\s+[\d(),.\s-]+$/.test(previous.text) &&
        /[A-Za-z]/.test(line.text) && !/\d/.test(line.text),
      );
      if (
        previous &&
        (splitDate || splitDescription) &&
        !/^\s*\d{1,2}-\w{3}-\d{4}\s*$/.test(line.text) &&
        !/(NAV\s+on|Market\s+Value\s+on|Total\s+Cost\s+Value|Closing\s+Unit\s+Balance)/i.test(line.text) &&
        Math.abs(previous.baseline - line.baseline) <= 3
      ) {
        lines[lines.length - 1] = {
          ...line,
          baseline: previous.baseline,
          chars: [...previous.chars, ...line.chars],
          text: `${previous.text} ${line.text}`,
        };
      } else {
        lines.push(line);
      }
    }
    // casparser's PDFium atom dedup can attach a different date layer to a
    // transaction row than pdf.js does. On affected statements the correct
    // date is printed as a bare-date line elsewhere on the same page. Keep
    // those candidates so a suspicious repeated date can be corrected.
    const bareDates = lines
      .filter((line) => /^\s*\d{1,2}-\w{3}-\d{4}\s*$/.test(line.text))
      .map((line) => casDate(line.text.trim()));
    const usedBareDates = new Set<number>();

    const found = detectTxnColumns(lines, 0);
    let colFirst = -1;
    let headerIdx = -1;
    let columns: Column[];
    if (found) {
      colFirst = found.first;
      headerIdx = found.last;
      columns = found.columns;
      lastColumns = columns;
    } else {
      columns = lastColumns;
    }

    let contLineIdx = -2;
    let contBaseline = 0;

    for (let i = 0; i < lines.length; i += 1) {
      const line = lines[i];
      const text = line.text;

      if (!period) {
        const m = STMT_PERIOD_RE.exec(text);
        if (m) period = { from: casDate(m[1]), to: casDate(m[2]) };
      }

      const amc = AMC_RE.exec(text.trim());
      if (amc) {
        currentAmc = amc[0];
        if (headerActive) {
          const warning = abandonedWarning(headerBuf, "AMC boundary");
          if (warning) parseWarnings.push(warning);
        }
        headerBuf = [];
        headerActive = false;
        holderNameLinesLeft = 0;
        continue;
      }

      if (text.includes("Folio No") && !DATE_CELL_RE.test(text)) {
        const m = FOLIO_LINE_RE.exec(text);
        if (m) {
          const folioNo = m[1].trim();
          const key = `${currentAmc ?? "UNKNOWN"}|${folioNo}`;
          if (!folios.has(key)) {
            folios.set(key, { folio: folioNo, amc: currentAmc ?? "UNKNOWN", schemes: [] });
          }
          currentFolio = folios.get(key)!;
          currentScheme = null;
          holderNameLinesLeft = currentFolio.schemes.length === 0 && !headerActive ? 2 : 0;
          if (headerActive) {
            const warning = abandonedWarning(headerBuf, "folio boundary");
            if (warning) parseWarnings.push(warning);
          }
          headerBuf = [];
          headerActive = true;
          continue;
        }
      }

      if (holderNameLinesLeft && currentFolio) {
        holderNameLinesLeft -= 1;
        const stripped = text.trim();
        if (looksLikeHolderName(stripped)) holderNameLinesLeft = 0;
        else if (isHeaderLine(stripped) || OPEN_BAL_RE.test(stripped)) holderNameLinesLeft = 0;
        // Deliberately do not store the holder name: privacy rule.
      }

      const opening = OPEN_BAL_RE.exec(text);
      if (opening) {
        if (headerActive) {
          currentScheme = buildScheme(headerBuf, period);
          if (currentScheme) currentFolio?.schemes.push(currentScheme);
          else {
            const region = headerBuf.map((s) => s.trim()).filter(Boolean).slice(0, 2).join(" / ").slice(0, 120);
            parseWarnings.push(
              `unparseable scheme header region before 'Opening Unit Balance' on page ${line.page}; the scheme and its transactions were skipped: ${JSON.stringify(region)}`,
            );
          }
          headerActive = false;
          headerBuf = [];
        }
        if (currentScheme) {
          currentScheme.open = toDecimal(opening[1]) ?? 0;
          currentScheme.closeCalculated = currentScheme.open;
        }
        continue;
      }

      let consumedFooter = false;
      if (currentScheme) {
        const closing = CLOSE_BAL_RE.exec(text);
        if (closing) {
          currentScheme.close = toDecimal(closing[1]) ?? 0;
          headerBuf = [];
          headerActive = true;
          consumedFooter = true;
        }
        const nav = NAV_RE.exec(text);
        if (nav) {
          currentScheme.valuation.date = casDate(nav[1]);
          currentScheme.valuation.nav = toDecimal(nav[2]) ?? 0;
          consumedFooter = true;
        }
        const valuation = VALUATION_RE.exec(text);
        if (valuation) {
          currentScheme.valuation.date = casDate(valuation[1]);
          currentScheme.valuation.value = toDecimal(valuation[2]) ?? 0;
          consumedFooter = true;
        }
        const cost = COST_VALUE_RE.exec(text);
        if (cost) {
          currentScheme.valuation.cost = toDecimal(cost[1]);
          consumedFooter = true;
        }
      }

      if (headerActive) {
        if (DATE_CELL_RE.test(text)) skip("header_region_dated");
        if (!consumedFooter && !(colFirst <= i && i <= headerIdx)) headerBuf.push(text);
        else skip("consumed_footer_or_header_window");
        continue;
      }
      if (!currentScheme) {
        if (DATE_CELL_RE.test(text) && debug?.examples && !debug.examples.no_scheme_dated) {
          debug.examples.no_scheme_dated = {
            page: line.page,
            shape: text.replace(/[A-Za-z]/g, "A").replace(/\d/g, "9").slice(0, 40),
            headerBufLines: headerBuf.length,
          };
        }
        skip(DATE_CELL_RE.test(text) ? "no_scheme_dated" : "no_scheme");
        continue;
      }

      if (columns.length && headerIdx >= 0 && i > headerIdx) {
        const cells = assignCells(line, columns);
        const dateCell = (cells.Date ?? "").trim();
        const description = (cells.Transaction ?? "").trim();
        const dateMatch = DATE_CELL_RE.exec(dateCell);
        if (!dateMatch) {
          if (text.includes("***") && debug?.examples && !debug.examples.no_date_marker) {
            debug.examples.no_date_marker = {
              page: line.page,
              keys: Object.keys(cells),
              dateShape: dateCell.replace(/[A-Za-z]/g, "A").replace(/\d/g, "9").slice(0, 30),
              descShape: description.replace(/[A-Za-z]/g, "A").replace(/\d/g, "9").slice(0, 30),
            };
          }
          if (debug?.examples && !debug.examples.no_date_with_date_text && /\d{1,2}-\w{3}-\d{4}/.test(text)) {
            debug.examples.no_date_with_date_text = {
              page: line.page,
              keys: Object.entries(cells).filter(([, v]) => v.trim()).map(([k]) => k),
              shape: text.replace(/[A-Za-z]/g, "A").replace(/\d/g, "9").slice(0, 50),
            };
          }
          skip(text.includes("***") ? "no_date_marker" : "no_date");
          if (
            i === contLineIdx + 1 &&
            contBaseline - line.baseline <= CONTINUATION_MAX_GAP &&
            currentScheme.transactions.length > 0
          ) {
            const tail = continuationText(cells);
            if (tail) {
              skip("continuation_merged");
              const txn = currentScheme.transactions[currentScheme.transactions.length - 1];
              txn.description = `${txn.description} ${tail}`;
              retypeTransaction(txn);
              contLineIdx = i;
              contBaseline = line.baseline;
            }
          }
          continue;
        }
        if (description.includes("***")) skip("marker_candidate_seen");
        if (!description) {
          if (debug?.examples) {
            const list = (debug.examples.no_descriptions ??= []) as unknown[];
            if (list.length < 10) list.push({
              page: line.page,
              keys: Object.entries(cells).filter(([, v]) => v.trim()).map(([k]) => k),
              shape: text.replace(/[A-Za-z]/g, "A").replace(/\d/g, "9").slice(0, 40),
              neighbours: [lines[i - 1], lines[i + 1]].filter(Boolean).map((l) => l.text.replace(/[A-Za-z]/g, "A").replace(/\d/g, "9").slice(0, 40)),
            });
          }
          skip("no_description");
          continue;
        }
        const amt = toDecimal(cells.Amount);
        const units = toDecimal(cells.Units);
        let nav = toDecimal(cells.Price) ?? toDecimal(cells.NAV);
        const balance = toDecimal(cells["Unit Balance"]);
        if (cells.Amount && /\d/.test(cells.Amount) && amt == null) skip("amount_unparsed");
        if (cells.Units && /\d/.test(cells.Units) && units == null) skip("units_unparsed");
        if (amt == null && units == null && balance == null && !description.startsWith("***")) {
          skip("marker_without_numbers");
          continue;
        }
        if (nav == null && amt != null && units != null && units !== 0) nav = Number((amt / units).toFixed(4));
        if (description.includes("NAV on") && debug?.examples && !debug.examples.nav_emitted) {
          debug.examples.nav_emitted = { navMatched: NAV_RE.test(text), text: text.slice(0, 120) };
        }
        let txnDate = casDate(dateMatch[1]);
        const previousTxn = currentScheme.transactions[currentScheme.transactions.length - 1];
        if (
          /redemption/i.test(description) &&
          previousTxn && previousTxn.date === txnDate
        ) {
          const candidateIndex = bareDates.findIndex(
            (date, index) => !usedBareDates.has(index) && date > txnDate,
          );
          if (candidateIndex >= 0) {
            txnDate = bareDates[candidateIndex];
            usedBareDates.add(candidateIndex);
          }
        }
        const txn: TransactionData = {
          date: txnDate,
          description,
          amount: amt,
          units,
          nav,
          balance,
          type: "",
          dividendRate: null,
          giftFolio: null,
        };
        retypeTransaction(txn);
        if (units != null) currentScheme.closeCalculated += units;
        currentScheme.transactions.push(txn);
        contLineIdx = i;
        contBaseline = line.baseline;
      } else {
        skip("no_columns_or_before_header");
      }
    }
  }

  if (headerActive) {
    const warning = abandonedWarning(headerBuf, "end of document");
    if (warning) parseWarnings.push(warning);
  }
  for (const folio of folios.values()) {
    for (const scheme of folio.schemes) {
      applyBalanceSignFix(scheme);
      parseWarnings.push(...reconcileBalances(scheme));
    }
  }

  return {
    statementPeriod: period ?? { from: "", to: "" },
    folios: [...folios.values()],
    casType: "DETAILED",
    fileType,
    parseWarnings,
  };
}
