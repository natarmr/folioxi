// Dev-only spike: browser-side PDF text extraction parity, no PII printed.
// Uses pdf.js text items (atom-equivalent) with baseline clustering that
// mirrors casparser/parsers/extract.py. Python counterpart:
// scripts/spike_extract_lines.py.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { getDocument } from "pdfjs-dist/legacy/build/pdf.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");

function passwords() {
  const out = [];
  for (const [key, value] of Object.entries(process.env)) {
    if (key.toUpperCase().includes("PASSWORD") && value?.trim()) out.push(value.trim());
  }
  try {
    const env = readFileSync(path.join(ROOT, "cas_inbox", ".env"), "utf8");
    for (const line of env.split(/\r?\n/)) {
      const i = line.indexOf("=");
      if (i < 0) continue;
      const key = line.slice(0, i);
      const value = line.slice(i + 1);
      if (key.toUpperCase().includes("PASSWORD") && value.trim()) out.push(value.trim());
    }
  } catch {}
  return [...new Set(out)];
}

const normalise = (text) => text.toLowerCase().replace(/[^a-z0-9]/g, "");
const sha = (text) => createHash("sha256").update(text).digest("hex");

function clusterLines(items, yTol = 1.5) {
  // Expand each text-show atom into positioned glyphs, as casparser does.
  const chars = [];
  for (const item of items) {
    if (!item.str) continue;
    const text = item.str;
    const left = item.transform[4];
    const width = item.width || text.length;
    const height = Math.abs(item.transform[3]) || item.height || 1;
    for (let i = 0; i < text.length; i += 1) {
      chars.push({
        text: text[i],
        x: left + (width * i) / Math.max(text.length, 1),
        y: item.transform[5],
        h: height,
      });
    }
  }
  const heights = chars.map((c) => c.h).sort((a, b) => a - b);
  const medianHeight = heights.length
    ? heights[Math.floor(heights.length / 2)]
    : 1;
  // casparser Line.text: 0.6 x median char height, floored at 1.5pt. pdf.js
  // coordinates carry the text-matrix scale, so the threshold must scale too.
  const gapTol = Math.max(1.5, 0.6 * medianHeight);
  const groups = [];
  for (const c of chars) {
    const group = groups.find((g) => Math.abs(g.y - c.y) <= yTol);
    if (group) group.chars.push(c);
    else groups.push({ y: c.y, chars: [c] });
  }
  return groups.map((g) => {
    g.chars.sort((a, b) => a.x - b.x);
    let text = "";
    let prevX = null;
    for (const c of g.chars) {
      if (prevX !== null && c.x - prevX > gapTol) text += " ";
      text += c.text;
      prevX = c.x;
    }
    return text;
  });
}

function metrics(lines) {
  const hashes = lines.map((line) => sha(normalise(line))).sort();
  const fingerprint = sha(hashes.join("")).slice(0, 12);
  const sorted = lines.map((line) => line.length).sort((a, b) => a - b);
  const median = sorted.length
    ? sorted.length % 2
      ? sorted[(sorted.length - 1) / 2]
      : (sorted[sorted.length / 2 - 1] + sorted[sorted.length / 2]) / 2
    : 0;
  return {
    lines: lines.length,
    lines_with_date: lines.filter((l) => /\d{1,2}[-/][A-Za-z]{3}[-/]\d{4}|\d{1,2}\/\d{1,2}\/\d{4}/.test(l)).length,
    lines_with_isin: lines.filter((l) => /\b(?:INF|INE)[A-Z0-9]{9}\b/.test(l)).length,
    lines_with_amount: lines.filter((l) => /\d[\d,]*\.\d{2}\b/.test(l)).length,
    median_line_chars: median,
    fingerprint,
  };
}

const file = process.argv[2];
if (!file) {
  console.log("usage: node web/scripts/spike-extract.mjs <cas.pdf>");
  process.exit(1);
}
const bytes = new Uint8Array(readFileSync(file));
let pdf = null;
for (const password of passwords()) {
  try {
    pdf = await getDocument({ data: bytes, password, useSystemFonts: true }).promise;
    break;
  } catch {
    // password unknown: never echo parser errors (they can quote CAS text)
  }
}
if (!pdf) {
  console.log(JSON.stringify({ error: "no configured password opened that PDF" }));
  process.exit(0);
}
const lines = [];
let chars = 0;
for (let pageNum = 1; pageNum <= pdf.numPages; pageNum += 1) {
  const page = await pdf.getPage(pageNum);
  const text = await page.getTextContent();
  chars += text.items.reduce((n, item) => n + (item.str?.length || 0), 0);
  lines.push(...clusterLines(text.items));
}
const result = metrics(lines);
result.pages = pdf.numPages;
result.chars = chars;
console.log(JSON.stringify(Object.fromEntries(Object.entries(result).sort())));
