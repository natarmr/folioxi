// Dev-only: compile web/lib/cas to CJS in a temp dir, parse a real CAS with
// pdf.js, and print ONLY aggregate counts (no scheme names or descriptions).
const { execFileSync } = require("node:child_process");
const { readFileSync } = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "../..");
const OUT = path.join(os.tmpdir(), "fundface-cas-compile");
const casDir = path.join(ROOT, "web/lib/cas");

execFileSync(
  process.execPath,
  [path.join(ROOT, "web/node_modules/typescript/bin/tsc"),
    path.join(casDir, "cams.ts"), path.join(casDir, "lines.ts"), path.join(casDir, "classify.ts"), path.join(casDir, "types.ts"),
    "--module", "commonjs", "--moduleResolution", "node", "--target", "es2022", "--esModuleInterop", "--skipLibCheck", "--outDir", OUT],
  { cwd: path.join(ROOT, "web"), stdio: "inherit" },
);

const { linesFromItems } = require(path.join(OUT, "lines.js"));
const cas = require(path.join(OUT, "cams.js"));
const { parseCamsDetailed } = cas;

function passwords() {
  const out = [];
  for (const [key, value] of Object.entries(process.env)) {
    if (key.toUpperCase().includes("PASSWORD") && value?.trim()) out.push(value.trim());
  }
  try {
    const env = readFileSync(path.join(ROOT, "cas_inbox", ".env"), "utf8");
    for (const line of env.split(/\r?\n/)) {
      const i = line.indexOf("=");
      if (i >= 0 && line.slice(0, i).toUpperCase().includes("PASSWORD") && line.slice(i + 1).trim()) {
        out.push(line.slice(i + 1).trim());
      }
    }
  } catch {}
  return [...new Set(out)];
}

async function main() {
  const file = process.argv[2];
  const { getDocument } = await import("pdfjs-dist/legacy/build/pdf.mjs");
  const bytes = new Uint8Array(readFileSync(file));
  let pdf = null;
  for (const password of passwords()) {
    try { pdf = await getDocument({ data: bytes, password, useSystemFonts: true }).promise; break; } catch {}
  }
  if (!pdf) { console.log(JSON.stringify({ error: "no configured password opened that PDF" })); return; }
  const pages = [];
  for (let pageNo = 1; pageNo <= pdf.numPages; pageNo += 1) {
    const page = await pdf.getPage(pageNo);
    const content = await page.getTextContent();
    pages.push(linesFromItems(content.items, pageNo));
  }
  // pdf.js v6 legacy proxies do not expose destroy(); no need for a spike.
  if (process.env.DEBUG === "1") {
    console.log(JSON.stringify(pages.map((page) => {
      const found = cas.detectTxnColumns(page, 0);
      return {
        lines: page.length,
        header: found ? { first: found.first, last: found.last, labels: found.columns.map((c) => c.label) } : null,
        dated_lines: page.filter((l) => /^\s*\d{1,2}[-\s]*[A-Za-z]{3}/.test(l.text)).length,
        words: found ? page.slice(found.first, found.last + 1).flatMap((l) => require(path.join(OUT, "lines.js")).wordsOnLine(l).map((w) => w[0])) : [],
      };
    })));
  }
  const debug = { skipped: {}, examples: {} };
  const data = parseCamsDetailed(pages, "CAMS", debug);
  if (process.env.DEBUG === "1") {
    console.log(JSON.stringify({ skipped: debug.skipped, examples: debug.examples }));
    console.log(JSON.stringify({ navLines: pages.flatMap((p) => p).filter((l) => l.text.includes("NAV on")).slice(0, 3).map((l) => l.text) }));
  }
  const schemes = data.folios.reduce((n, f) => n + f.schemes.length, 0);
  const txns = data.folios.reduce((n, f) => n + f.schemes.reduce((m, s) => m + s.transactions.length, 0), 0);
  const withIsin = data.folios.reduce((n, f) => n + f.schemes.filter((s) => /^INF[0-9A-Z]{8}\d$/.test(s.isin || "")).length, 0);
  const withTxnDate = data.folios.reduce((n, f) => n + f.schemes.reduce((m, s) => m + s.transactions.filter((t) => /^\d{4}-\d{2}-\d{2}$/.test(t.date)).length, 0), 0);
  console.log(JSON.stringify({
    pages: pages.length,
    folios: data.folios.length,
    schemes,
    transactions: txns,
    schemes_with_full_isin: withIsin,
    transactions_with_iso_date: withTxnDate,
    parse_warnings: data.parseWarnings.length,
    per_scheme_txn_counts: data.folios.flatMap((f) => f.schemes.map((s) => s.transactions.length)),
    per_scheme_types: data.folios.flatMap((f) => f.schemes.map((s) => s.transactions.map((t) => t.type))),
    misc_shapes: data.folios.flatMap((f) => f.schemes.flatMap((s) => s.transactions.filter((t) => t.type === "MISC").map((t) => t.description.replace(/[A-Za-z]/g, "A").replace(/\d/g, "9").slice(0, 40)))),
    kinds: data.folios.flatMap((f) => f.schemes.flatMap((s) => s.transactions.map((t) => t.type)))
      .reduce((acc, k) => { acc[k] = (acc[k] || 0) + 1; return acc; }, {}),
  }));
}

main().catch((error) => {
  const stack = String(error?.stack || "").split("\n").slice(0, 4);
  console.log(JSON.stringify({ error: error?.name || "Error", stack }));
});
