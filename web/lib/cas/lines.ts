// Positioned text extraction from pdf.js text items, mirroring
// casparser/parsers/extract.py (baseline clustering, atom overlay dedup,
// Line.text gap-based spacing). Pure: no DOM, no file IO.

export interface PdfTextItem {
  str: string;
  transform: number[];
  width?: number;
  height?: number;
  fontName?: string;
}

export interface Char {
  text: string;
  x0: number;
  x1: number;
  y: number; // typographic baseline
  h: number;
  /** Index of the pdf.js text-show atom this glyph came from. */
  atomId?: number;
}

export interface Line {
  page: number;
  baseline: number;
  chars: Char[];
  text: string;
}

interface Atom {
  text: string;
  x0: number;
  x1: number;
  y: number;
  h: number;
  font: string;
}

const Y_TOL = 1.5;
const Y_OVERLAY_ROW_TOL = 3.0;
const Y_OVERLAY_MIN_OFFSET = 0.05;
const X_OVERLAY_MIN_FRAC = 0.5;

function median(values: number[]): number {
  if (!values.length) return 1;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

/** Drop duplicate glyph layers rendered ~0.7pt apart in the same font. */
function dedupeOverlay(atoms: Atom[]): Atom[] {
  const kept: Atom[] = [];
  for (const atom of atoms) {
    const duplicate = kept.find((other) => {
      if (other.font !== atom.font) return false;
      const dy = Math.abs(other.y - atom.y);
      if (dy < Y_OVERLAY_MIN_OFFSET || dy > Y_OVERLAY_ROW_TOL) return false;
      const overlap = Math.min(other.x1, atom.x1) - Math.max(other.x0, atom.x0);
      const narrower = Math.min(other.x1 - other.x0, atom.x1 - atom.x0);
      return narrower > 0 && overlap / narrower >= X_OVERLAY_MIN_FRAC;
    });
    if (!duplicate) kept.push(atom);
  }
  return kept;
}

/** Convert one page of pdf.js text items into baseline-clustered lines. */
export function linesFromItems(items: PdfTextItem[], page: number): Line[] {
  const atoms: Atom[] = [];
  for (const item of items) {
    if (!item.str) continue;
    // casparser drops the "Mangal" font that NSDL/CDSL use to overlay Hindi
    // translations. pdf.js items are single-font text-show ops, so an item
    // containing Devanagari is that overlay — drop the whole atom.
    if (/[\u0900-\u097F]/.test(item.str)) continue;
    const x0 = item.transform[4] ?? 0;
    const width = item.width || item.str.length;
    atoms.push({
      text: item.str,
      x0,
      x1: x0 + width,
      y: item.transform[5] ?? 0,
      h: Math.abs(item.transform[3]) || item.height || 1,
      font: item.fontName || "",
    });
  }

  const surviving = dedupeOverlay(atoms);

  const chars: Char[] = [];
  for (const [atomId, atom] of surviving.entries()) {
    const n = atom.text.length;
    for (let i = 0; i < n; i += 1) {
      chars.push({
        atomId,
        text: atom.text[i],
        x0: atom.x0 + ((atom.x1 - atom.x0) * i) / Math.max(n, 1),
        x1: atom.x0 + ((atom.x1 - atom.x0) * (i + 1)) / Math.max(n, 1),
        y: atom.y,
        h: atom.h,
      });
    }
  }

  const groups: Array<{ baseline: number; chars: Char[] }> = [];
  for (const ch of chars) {
    const group = groups.find((g) => Math.abs(g.baseline - ch.y) <= Y_TOL);
    if (group) group.chars.push(ch);
    else groups.push({ baseline: ch.y, chars: [ch] });
  }
  groups.sort((a, b) => b.baseline - a.baseline); // top-down

  const gapTol = Math.max(1.5, 0.6 * median(chars.map((c) => c.h)));
  return groups.map((group) => {
    const sorted = [...group.chars].sort((a, b) => a.x0 - b.x0);
    let text = "";
    let prevX1: number | null = null;
    for (const ch of sorted) {
      if (prevX1 !== null && ch.x0 - prevX1 > gapTol) text += " ";
      text += ch.text;
      prevX1 = ch.x1;
    }
    return { page, baseline: group.baseline, chars: sorted, text };
  });
}

/** casparser's _words_on_line: [(text, x0, x1)] split on x-gap > minGap. */
export function wordsOnLine(line: Line, minGap = 1.5): Array<[string, number, number]> {
  const words: Array<[string, number, number]> = [];
  let current = "";
  let x0 = 0;
  let x1 = 0;
  for (const ch of line.chars) {
    if (current && ch.x0 - x1 > minGap) {
      words.push([current, x0, x1]);
      current = "";
    }
    if (!current) x0 = ch.x0;
    current += ch.text;
    x1 = ch.x1;
  }
  if (current) words.push([current, x0, x1]);
  // pdf.js text items carry literal space glyphs; casparser's PDFium chars
  // infer spaces from x-gaps instead. Split tokens so header labels compare
  // exactly ("Date" not "Date ") without changing cell assignment.
  return words.flatMap(([text, start, end]) =>
    text.trim().split(/\s+/).filter(Boolean).map((token) => [token, start, end] as [string, number, number]),
  );
}
