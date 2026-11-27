// Dev-only diagnostic for pdf.js text-item geometry. Prints aggregates only.
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { getDocument } from "pdfjs-dist/legacy/build/pdf.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");
const passwords = [];
for (const [key, value] of Object.entries(process.env)) {
  if (key.toUpperCase().includes("PASSWORD") && value?.trim()) passwords.push(value.trim());
}
try {
  const env = readFileSync(path.join(ROOT, "cas_inbox", ".env"), "utf8");
  for (const line of env.split(/\r?\n/)) {
    const i = line.indexOf("=");
    if (i < 0) continue;
    if (line.slice(0, i).toUpperCase().includes("PASSWORD") && line.slice(i + 1).trim()) {
      passwords.push(line.slice(i + 1).trim());
    }
  }
} catch {}

const bytes = new Uint8Array(readFileSync(process.argv[2]));
let pdf = null;
for (const password of passwords) {
  try { pdf = await getDocument({ data: bytes, password, useSystemFonts: true }).promise; break; } catch {}
}
if (!pdf) { console.log("no password worked"); process.exit(0); }
const page = await pdf.getPage(1);
const text = await page.getTextContent();
const ys = text.items.map((i) => Math.round((i.transform?.[5] ?? 0) * 10) / 10);
const xs = text.items.map((i) => Math.round((i.transform?.[4] ?? 0) * 10) / 10);
const lens = text.items.map((i) => (i.str || "").length);
const uniq = (a) => [...new Set(a)].length;
const digits = text.items.filter((i) => /\d/.test(i.str || "")).length;
console.log(JSON.stringify({
  items: text.items.length,
  distinct_y: uniq(ys),
  distinct_x: uniq(xs),
  y_min: Math.min(...ys), y_max: Math.max(...ys),
  x_min: Math.min(...xs), x_max: Math.max(...xs),
  max_item_len: Math.max(...lens),
  items_with_digits: digits,
  sample_transforms: text.items.slice(0, 3).map((i) => i.transform?.map((n) => Math.round(n * 10) / 10)),
}));
