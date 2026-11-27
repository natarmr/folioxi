// Browser port of casparser/parsers/cdsl.py (holdings-only CDSL / NSDL CAS).
//
// PRIVACY: this module never reads or emits investor name, PAN, email, phone,
// address, dp_id, client_id, PRAN or folio holder. Account keys derived from
// DP/Client ids, UCC and folio numbers are used in-memory only and never
// leave `parseCdsl`. Only public scheme identifiers (ISIN, scheme name) and
// holding quantities/values survive into the returned object. No raw CAS text
// is logged or returned in debug data — debug carries counts/shapes only.
//
// Pure: takes positioned lines from `lines.ts`, returns plain numbers / ISO
// date strings. No file IO, no DOM/Node APIs, no new dependencies.

import { casDate } from "./classify";
import type { Line } from "./lines";

// ---------------------------------------------------------------------------
// Public, PII-free shapes. Field names are snake_case to match casparser's
// JSON and `portfolioFromCdslCas` (web/lib/ingest/cdsl.ts).
// ---------------------------------------------------------------------------

export interface CdslStatementPeriod {
  from: string;
  to: string;
}

export interface CdslMutualFund {
  name: string | null;
  isin: string;
  amfi: string | null;
  balance: number;
  nav: number;
  value: number;
  total_cost: number | null;
  ucc: string | null;
  folio: string | null;
  pnl: number | null;
  return: number | null;
}

export interface CdslEquity {
  name: string | null;
  isin: string;
  num_shares: number;
  price: number;
  value: number;
}

export interface CdslAccount {
  name: string;
  type: string;
  folios: number;
  balance: number;
  equities: CdslEquity[];
  mutual_funds: CdslMutualFund[];
  bonds: unknown[];
}

export interface CdslCASData {
  accounts: CdslAccount[];
  statement_period: CdslStatementPeriod;
  file_type: "CDSL" | "NSDL";
  parse_warnings: string[];
}

// Counts-only debug surface: no text from the PDF is ever stored here.
export interface CdslDebug {
  skipped: Record<string, number>;
  examples?: Record<string, unknown>;
}

// ---------------------------------------------------------------------------
// Patterns (mirrors cdsl.py module-level constants)
// ---------------------------------------------------------------------------

const ISIN_RE = /^[A-Z]{2}[0-9A-Z]{9}\d$/;
const INF_ISIN_RE = /^INF[0-9A-Z]{8}\d$/;
const ISIN_ANYWHERE_RE = /\bIN[EF9][0-9A-Z]{8}\d\b/i;
const NUMERIC_RE = /^-?(?:[\d,]+(?:\.\d+)?|\.\d+)$/;
const FOLIO_TAIL_RE = /^\d+\/\d+$/;
const PERIOD_RE =
  /(?:for\s+the\s+period\s+from|statement\s+for\s+the\s+period\s+from)\s+(\d{2}[-/][A-Za-z0-9]{2,3}[-/]\d{4})\s+to\s+(\d{2}[-/][A-Za-z0-9]{2,3}[-/]\d{4})/i;
const DEMAT_TYPE_RE = /^(CDSL|NSDL)\s+Demat\s+Account\s*$/i;
const PAN_RE = /(.+?)\s*\(\s*PAN\s*:\s*([^)]+?)\s*\)/i;
const SUMMARY_DPC_RE = /DP\s*Id\s*:\s*(\S+?)\s+Client\s*Id\s*:\s*(\d+)/i;
const SECTION_DPC_RE =
  /DP\s*Name\s*:\s*(.+?)\s+DP\s*ID\s*:\s*(\S+)\s+CLIENT\s*ID\s*:\s*(\S+)/is;
const SECTION_BOID_RE =
  /DP\s*Name\s*:\s*(.+?)\s+(?:BO\s*ID|DPID)\s*:\s*([A-Z0-9]{16})/is;
const MF_FOLIOS_RE = /^Mutual\s+Fund\s+Folios/i;
const SOFT_HYPHEN = "\u00ad";

// ---------------------------------------------------------------------------
// Block/Cell reconstruction from positioned lines.
//
// casparser's `pageobj.blocks_from_atoms` clusters text-show atoms into lines
// (already done by `lines.ts`), then into blocks by a <=9pt y-gap, then groups
// atoms into vertical strips/cells by x_left alignment. The browser only sees
// `Line[]`, so atoms are approximated by gap-delimited char runs on each line
// and the same clustering rules are applied here. This is the main divergence
// from Python and needs oracle verification on real CDSL PDFs.
// ---------------------------------------------------------------------------

const Y_BLOCK_TOL = 9.0;
const X_LEFT_TOL = 3.0;
const STRIP_VERTICAL_GAP = 9.0;
const CENTER_LEFT_ALIGN_TOL = 1.0;
const LEFT_EDGE_X = 100.0;

interface Atom {
  text: string;
  x0: number;
  x1: number;
  y: number; // baseline; higher value = higher on page (same direction as y_top)
}

interface Cell {
  x0: number;
  x1: number;
  text: string;
}

interface Block {
  page: number;
  cells: Cell[];
  text: string; // cells joined by "\t\t" (Block.text() in Python)
}

/** One gap-delimited run of chars ≈ one pdfium text-show atom. */
function lineAtoms(line: Line): Atom[] {
  // Prefer the real pdf.js text-show atom ids carried on each glyph — these
  // are the direct equivalent of PDFium's page objects used by pageobj.py.
  // Only fall back to x-gap clustering for lines built without atom ids.
  const hasAtoms = line.chars.every((ch) => ch.atomId !== undefined);
  const heights = line.chars.map((c) => c.h).sort((a, b) => a - b);
  const gap = Math.max(1.5, 0.6 * (heights[Math.floor(heights.length / 2)] ?? 1));
  const out: Atom[] = [];
  let cur = "";
  let x0 = 0;
  let x1 = 0;
  let currentAtom: number | undefined;
  for (const ch of line.chars) {
    const split = hasAtoms ? ch.atomId !== currentAtom : Boolean(cur) && ch.x0 - x1 > gap;
    if (cur && split) {
      out.push({ text: cur, x0, x1, y: line.baseline });
      cur = "";
    }
    if (!cur) {
      x0 = ch.x0;
      x1 = ch.x1;
      currentAtom = ch.atomId;
    }
    cur += ch.text;
    x1 = ch.x1;
  }
  if (cur) out.push({ text: cur, x0, x1, y: line.baseline });
  return out;
}

/** `_column_cluster`: group atoms into vertical strips (multi-line cells). */
function columnCluster(atoms: Atom[]): Atom[][] {
  const strips: Atom[][] = [];
  const sorted = [...atoms].sort((a, b) => b.y - a.y || a.x0 - b.x0);
  for (const a of sorted) {
    let placed = false;
    const aCenter = (a.x0 + a.x1) / 2;
    for (const strip of strips) {
      const last = strip[strip.length - 1];
      const xOk = Math.abs(a.x0 - last.x0) <= X_LEFT_TOL;
      const dy = last.y - a.y;
      const yOk = -0.1 <= dy && dy <= STRIP_VERTICAL_GAP;
      if (!xOk || !yOk) continue;
      // Left-edge columns: trust x_left. Mid-table: also require the centre
      // to drift, so centre-aligned stacked headers don't collapse.
      const atLeftEdge = a.x0 < LEFT_EDGE_X;
      const lastCenter = (last.x0 + last.x1) / 2;
      const centerDrifts = Math.abs(aCenter - lastCenter) > CENTER_LEFT_ALIGN_TOL;
      if (atLeftEdge || centerDrifts) {
        strip.push(a);
        placed = true;
        break;
      }
    }
    if (!placed) strips.push([a]);
  }
  return strips;
}

/** `_join_column_atoms`: splice soft-hyphenated fragments, join lines with \n. */
function joinColumnAtoms(atoms: Atom[]): string {
  const pieces: string[] = [];
  let continuation = false;
  const sorted = [...atoms].sort((a, b) => b.y - a.y || a.x0 - b.x0);
  for (const atom of sorted) {
    const part = atom.text.trim();
    if (!part) continue;
    if (continuation) pieces[pieces.length - 1] += part;
    else pieces.push(part);
    if (pieces[pieces.length - 1].endsWith(SOFT_HYPHEN)) {
      pieces[pieces.length - 1] = pieces[pieces.length - 1].slice(0, -1);
      continuation = true;
    } else {
      continuation = false;
    }
  }
  return pieces.join("\n").split(SOFT_HYPHEN).join("");
}

function cellsFromAtoms(atoms: Atom[]): Cell[] {
  const strips = columnCluster(atoms);
  strips.sort(
    (a, b) =>
      Math.min(...a.map((x) => x.x0)) - Math.min(...b.map((x) => x.x0)),
  );
  const cells: Cell[] = [];
  for (const strip of strips) {
    const joined = joinColumnAtoms(strip);
    if (!joined) continue;
    cells.push({
      x0: Math.min(...strip.map((a) => a.x0)),
      x1: Math.max(...strip.map((a) => a.x1)),
      text: joined,
    });
  }
  return cells;
}

/** `blocks_from_atoms`, driven by `lines.ts` output instead of raw atoms. */
function blocksFromLines(linesByPage: Line[][]): Block[] {
  const blocks: Block[] = [];
  linesByPage.forEach((rawLines, idx) => {
    const page = idx + 1; // index.ts pushes one entry per page, in order
    let current: Line[] = [];
    let prevY: number | null = null;
    const flush = () => {
      if (!current.length) return;
      const cells = cellsFromAtoms(current.flatMap(lineAtoms));
      if (cells.length) {
        blocks.push({
          page,
          cells,
          text: cells.map((c) => c.text).filter(Boolean).join("\t\t"),
        });
      }
      current = [];
      prevY = null;
    };
    for (const line of rawLines) {
      if (prevY !== null && prevY - line.baseline <= Y_BLOCK_TOL) {
        current.push(line);
      } else {
        flush();
        current = [line];
      }
      prevY = line.baseline;
    }
    flush();
  });
  return blocks;
}

// ---------------------------------------------------------------------------
// Decimal helpers (`_to_decimal`, `_opt_decimal`, `_looks_numeric`, `_rel_close`)
// ---------------------------------------------------------------------------

function toDec(value: string | null | undefined): number {
  if (value == null) return 0;
  const s = String(value).replace(/,/g, "").trim();
  if (!s || s === "-" || s === "--" || s === "N.A" || s === "NA") return 0;
  const n = Number(s);
  return Number.isFinite(n) ? n : 0;
}

function optDec(value: string | null | undefined): number | null {
  if (value == null) return null;
  const s = String(value).replace(/,/g, "").trim();
  if (!s || s === "-" || s === "--" || s === "N.A" || s === "NA") return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
}

function looksNumeric(value: string): boolean {
  return NUMERIC_RE.test(value.trim());
}

function relClose(a: number, b: number, rel = 0.005): boolean {
  if (b === 0) return Math.abs(a) <= 0.01;
  return Math.abs(a - b) / Math.abs(b) <= rel;
}

/** Period dates are normalised to ISO (Python keeps the printed dd-Mon-yyyy). */
function periodDate(raw: string): string {
  const s = raw.trim();
  const fromAlpha = casDate(s);
  if (/^\d{4}-\d{2}-\d{2}$/.test(fromAlpha)) return fromAlpha;
  const m = /^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$/.exec(s);
  if (m) return `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
  return fromAlpha;
}

// `_find_period`
function findPeriod(blocks: Block[]): CdslStatementPeriod {
  for (const b of blocks) {
    const m = PERIOD_RE.exec(b.text);
    if (m) return { from: periodDate(m[1]), to: periodDate(m[2]) };
  }
  return { from: "", to: "" };
}

// ---------------------------------------------------------------------------
// Internal account keys (never emitted, never logged)
// ---------------------------------------------------------------------------

interface AccountKey {
  typeWord: string;
  dpId: string;
  clientId: string;
}

function accountKey(typeWord: string, dpId: string, clientId: string): string {
  return `${typeWord.toUpperCase()}|${dpId.trim()}|${clientId.trim()}`;
}

/** `_split_bo_id`: 16-char BO ID -> (typeWord, dpId, clientId). */
function splitBoId(boId: string): AccountKey | null {
  if (boId.length !== 16) return null;
  if (boId.slice(0, 2).toUpperCase() === "IN") {
    return { typeWord: "NSDL", dpId: boId.slice(0, 8), clientId: boId.slice(8) };
  }
  if (/^\d+$/.test(boId)) {
    return { typeWord: "CDSL", dpId: boId.slice(0, 8), clientId: boId.slice(8) };
  }
  return null;
}

function newAccount(name: string, type: string, folios: number, balance: number): CdslAccount {
  return { name, type, folios, balance, equities: [], mutual_funds: [], bonds: [] };
}

// ---------------------------------------------------------------------------
// Summary-row recognisers (page 2)
// ---------------------------------------------------------------------------

function isSummaryDematRow(b: Block): boolean {
  if (b.cells.length !== 4) return false;
  if (!DEMAT_TYPE_RE.test(b.cells[0].text.trim())) return false;
  return SUMMARY_DPC_RE.test(b.cells[1].text);
}

function isSummaryMfFoliosRow(b: Block): boolean {
  if (b.cells.length !== 4) return false;
  return MF_FOLIOS_RE.test(b.cells[0].text.trim());
}

interface SummaryAccount {
  account: CdslAccount;
  key: string;
}

/** `_account_from_summary_row`, with owners/dp_id/client_id stripped. */
function accountFromSummaryRow(b: Block): SummaryAccount | null {
  const typeMatch = DEMAT_TYPE_RE.exec(b.cells[0].text.trim());
  if (!typeMatch) return null;
  const typeWord = typeMatch[1].toUpperCase();
  const brokerDp = b.cells[1].text;
  const lines = brokerDp.split("\n").map((ln) => ln.trim()).filter(Boolean);
  const broker = lines[0] ?? "";
  const dpc = SUMMARY_DPC_RE.exec(brokerDp);
  const dpId = dpc?.[1] ?? "";
  const clientId = dpc?.[2] ?? "";
  const folios = Math.trunc(toDec(b.cells[2].text));
  const balance = toDec(b.cells[3].text);
  return {
    account: newAccount(broker, `${typeWord} Demat Account`, folios, balance),
    key: accountKey(typeWord, dpId, clientId),
  };
}

/** `_mf_folios_account_from_summary`, without owners. */
function mfFoliosAccountFromSummary(b: Block): CdslAccount {
  const foliosMatch = /(\d+)/.exec(b.cells[1].text);
  const folios = foliosMatch ? Number.parseInt(foliosMatch[1], 10) : 0;
  const balance = toDec(b.cells[3].text);
  return newAccount("Mutual Fund Folios", "Mutual Fund Folios", folios, balance);
}

// ---------------------------------------------------------------------------
// Holdings row parsers
// ---------------------------------------------------------------------------

function isHoldingsHeader(b: Block): boolean {
  const txt = b.text;
  if (ISIN_ANYWHERE_RE.test(txt)) return false;
  const l = txt.toLowerCase().replace(/\n/g, " ").replace(/\t\t/g, " ");
  if (l.includes("isin") && (l.includes("security") || l.includes("scheme name"))) return true;
  if (l.includes("current") && l.includes("bal") && l.includes("market")) return true;
  return false;
}

function isTotalRow(b: Block): boolean {
  const first = b.cells[0]?.text.trim().toLowerCase() ?? "";
  return first === "sub total" || first === "total" || first === "grand total";
}

interface EquityRow {
  isin: string;
  name: string | null;
  numShares: number;
  price: number;
  value: number;
}

/** `_parse_holdings_row`: ISIN | name... | balances... | market price | value. */
function parseHoldingsRow(b: Block): EquityRow | null {
  if (!b.cells.length) return null;
  const first = b.cells[0].text.trim();
  if (!ISIN_RE.test(first)) return null;
  const cells = b.cells;
  let dataStart: number | null = null;
  for (let i = 1; i < cells.length; i += 1) {
    const t = cells[i].text.trim();
    if (looksNumeric(t) || t === "--" || t === "-") {
      dataStart = i;
      break;
    }
  }
  if (dataStart === null || cells.length - dataStart < 3) return null;
  const name =
    cells
      .slice(1, dataStart)
      .map((c) => c.text.replace(/\n/g, " ").trim())
      .filter((t) => t && t !== "@")
      .join(" ") || null;
  return {
    isin: first,
    name,
    numShares: toDec(cells[dataStart].text),
    price: toDec(cells[cells.length - 2].text),
    value: toDec(cells[cells.length - 1].text),
  };
}

/** `_resolve_cdsl_mf_pnl_returns`. */
function resolvePnlReturns(
  numerics: string[],
  value: number,
  invested: number | null,
  hasDistribCol: boolean,
): [number | null, number | null] {
  if (!hasDistribCol) return [null, null];
  const valueIdx = numerics.length >= 4 ? 3 : 2;
  const remaining = numerics
    .slice(valueIdx + 1)
    .map((n) => toDec(n))
    .filter((r) => r !== 0);

  const expected: number | null = invested !== null && invested > 0 ? value - invested : null;
  let pnl: number | null = null;
  let ret: number | null = null;

  if (expected !== null) {
    for (const r of remaining) {
      if (relClose(r, expected)) {
        pnl = r;
        break;
      }
    }
    if (pnl === null && numerics.length >= 6) {
      const pos = optDec(numerics[numerics.length - 2]);
      if (pos !== null && relClose(pos, expected)) pnl = pos;
    }
  }

  const others = remaining.filter((r) => r !== pnl);
  if (pnl !== null && others.length) {
    ret = others[others.length - 1];
  } else if (pnl === null && expected !== null) {
    for (const r of others) {
      if (Math.abs(r) < 100) {
        ret = r;
        break;
      }
    }
  } else if (numerics.length >= 5) {
    ret = optDec(numerics[numerics.length - 1]);
  }

  if (pnl === 0) pnl = null;
  if (ret === 0) ret = null;
  return [pnl, ret];
}

/**
 * `_parse_mf_holdings_row`, including folio-tail splice and P&L resolution.
 * The folio is used only to locate the distribution-mode / numeric columns —
 * it is never emitted (see privacy note on `CdslMutualFund`).
 */
function parseMfHoldingsRow(b: Block): CdslMutualFund | null {
  const cells = b.cells;
  if (cells.length < 5) return null;
  let isinIdx: number | null = null;
  for (let i = 0; i < Math.min(3, cells.length); i += 1) {
    if (ISIN_RE.test(cells[i].text.trim())) {
      isinIdx = i;
      break;
    }
  }
  if (isinIdx === null) return null;
  const isin = cells[isinIdx].text.trim();
  const name =
    cells
      .slice(0, isinIdx)
      .map((c) => c.text.replace(/\n/g, " ").trim())
      .filter((t) => t)
      .join(" ") || null;

  let folio: string | null = null;
  let folioEnd = isinIdx + 1;
  if (isinIdx + 1 < cells.length) folio = cells[isinIdx + 1].text.trim() || null;
  if (folio && isinIdx + 2 < cells.length) {
    const tail = cells[isinIdx + 2].text.trim();
    if (FOLIO_TAIL_RE.test(tail)) {
      folio += tail;
      folioEnd = isinIdx + 2;
    }
  }

  const discIdx = folioEnd + 1;
  const hasDistribCol = discIdx < cells.length && !looksNumeric(cells[discIdx].text);
  const dataStart = discIdx + (hasDistribCol ? 1 : 0);
  const numerics = cells
    .slice(dataStart)
    .map((c) => c.text.trim())
    .filter(looksNumeric);
  if (numerics.length < 3) return null;

  const balance = toDec(numerics[0]);
  const nav = toDec(numerics[1]);
  let invested: number | null;
  let value: number;
  if (numerics.length >= 4) {
    invested = optDec(numerics[2]);
    value = toDec(numerics[3]);
  } else {
    invested = null;
    value = toDec(numerics[2]);
  }
  const [pnl, ret] = resolvePnlReturns(numerics, value, invested, hasDistribCol);

  // `ucc` is an investor client code and `folio` is semi-identifying: both
  // are withheld under the browser privacy rule. Python emits them; the ingest
  // reducer reads neither, so this has no effect on the engine Portfolio.
  return {
    name,
    isin,
    amfi: null, // browser has no bundled ISIN database (see README)
    balance,
    nav,
    value,
    total_cost: invested,
    ucc: null,
    folio: null,
    pnl,
    return: ret,
  };
}

// ---------------------------------------------------------------------------
// Main entry point (`parse_cdsl`)
// ---------------------------------------------------------------------------

/**
 * Parse a CDSL / NSDL holdings-only CAS from positioned lines.
 *
 * Pure and PII-free: the returned object contains no investor identity, DP or
 * client ids, owners or PRAN. `equities` are retained only so the ingest
 * reducer can count them as out-of-scope; `bonds` is always empty (the Python
 * dedicated CDSL parser never constructs bond rows either).
 */
export function parseCdsl(
  linesByPage: Line[][],
  fileType: "CDSL" | "NSDL",
  debug?: CdslDebug,
): CdslCASData {
  const skip = (reason: string) => {
    if (debug) debug.skipped[reason] = (debug.skipped[reason] ?? 0) + 1;
  };
  const blocks = blocksFromLines(linesByPage);
  if (debug?.examples) {
    debug.examples.blockShapes = blocks.slice(0, 40).map((b) => ({
      page: b.page,
      cells: b.cells.length,
      shape: b.text.replace(/[A-Za-z]/g, "A").replace(/\d/g, "9").slice(0, 70),
    }));
  }
  const period = findPeriod(blocks);

  // Phase 1: account roster from page-2 summary.
  const accountsByKey = new Map<string, CdslAccount>();
  const orderedAccounts: CdslAccount[] = [];
  let mfFoliosAccount: CdslAccount | null = null;

  for (const b of blocks) {
    if (b.page !== 2) continue;
    const txt = b.text;
    const ltxt = txt.toLowerCase();
    // Owner lines are intentionally ignored (PAN / holder name = PII).
    if (ltxt.includes("in the single name of") || ltxt.includes("in the joint name")) continue;
    if (PAN_RE.test(txt) && !txt.includes("Mutual")) continue;
    if (isSummaryDematRow(b)) {
      const parsed = accountFromSummaryRow(b);
      if (parsed && !accountsByKey.has(parsed.key)) {
        accountsByKey.set(parsed.key, parsed.account);
        orderedAccounts.push(parsed.account);
      }
      continue;
    }
    if (isSummaryMfFoliosRow(b)) {
      if (mfFoliosAccount === null) {
        mfFoliosAccount = mfFoliosAccountFromSummary(b);
        orderedAccounts.push(mfFoliosAccount);
      }
      continue;
    }
  }

  // Python Phase 2 (descriptive MF blocks -> scheme-code -> UCC map) is
  // deliberately not ported: UCC is an investor client code, and the engine
  // reducer does not consume it. See cdsl-README.md.

  // Phase 3: walk post-cover pages for holdings tables.
  let curAccount: CdslAccount | null = null;
  let curMode: "equities" | "mf_holdings" | null = null;

  for (const b of blocks) {
    if (b.page < 3) continue;
    const txt = b.text;
    const ltxt = txt.toLowerCase();

    // Per-account section header: `DP Name : ... BO ID : <16 chars>`.
    const bo = SECTION_BOID_RE.exec(txt);
    if (bo) {
      const key = splitBoId(bo[2]);
      curAccount = key ? accountsByKey.get(accountKey(key.typeWord, key.dpId, key.clientId)) ?? null : null;
      curMode = null;
      skip("section_boid_header");
      continue;
    }

    // Or `DP Name : ... DP ID : ... CLIENT ID : ...`.
    const dpc = SECTION_DPC_RE.exec(txt);
    if (dpc) {
      const upper = txt.toUpperCase();
      const typeWord = upper.includes("NSDL") && !upper.includes("CDSL") ? "NSDL" : "CDSL";
      curAccount = accountsByKey.get(accountKey(typeWord, dpc[2], dpc[3])) ?? null;
      curMode = null;
      skip("section_dpc_header");
      continue;
    }

    // Transaction statement switches holdings mode off.
    if (ltxt.includes("statement of transactions")) {
      curMode = null;
      skip("txn_section");
      continue;
    }

    if (ltxt.includes("holding statement") && ltxt.includes("as on")) {
      curMode = "equities";
      skip("holding_header");
      continue;
    }
    if (ltxt.includes("mutual fund units held as on")) {
      curAccount = mfFoliosAccount;
      curMode = "mf_holdings";
      skip("mf_holdings_header");
      continue;
    }

    if (isHoldingsHeader(b) || isTotalRow(b)) {
      skip("header_or_total");
      continue;
    }

    if (curAccount === null || curMode === null) {
      skip("no_account_or_mode");
      continue;
    }

    if (curMode === "equities") {
      const row = parseHoldingsRow(b);
      if (!row) {
        skip("no_equity_row");
        continue;
      }
      // CDSL lists ETFs (INF ISINs) in the equity table; they are semantically
      // mutual-fund units and must reach the ingest reducer's mutual_funds.
      if (INF_ISIN_RE.test(row.isin)) {
        curAccount.mutual_funds.push({
          name: row.name,
          isin: row.isin,
          amfi: null,
          balance: row.numShares,
          nav: row.price,
          value: row.value,
          total_cost: null,
          ucc: null,
          folio: null,
          pnl: null,
          return: null,
        });
        skip("etf_as_mf");
      } else {
        curAccount.equities.push({
          name: row.name,
          isin: row.isin,
          num_shares: row.numShares,
          price: row.price,
          value: row.value,
        });
      }
    } else {
      const mf = parseMfHoldingsRow(b);
      if (mf) curAccount.mutual_funds.push(mf);
      else skip("no_mf_row");
    }
  }

  return {
    accounts: orderedAccounts,
    statement_period: period,
    file_type: fileType,
    parse_warnings: [],
  };
}
