// Dev-only: full browser-path Result parity harness. Prints PII-free summary.
const { execFileSync } = require("node:child_process");
const { readFileSync } = require("node:fs");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "../..");
const WEB = path.join(ROOT, "web");
const OUT = "C:/Users/ramra/AppData/Local/Temp/opencode/fundface-parity";

execFileSync(process.execPath, [
  path.join(WEB, "node_modules/typescript/bin/tsc"), "-p", path.join(WEB, "tsconfig.parity.json"),
], { cwd: WEB, stdio: "inherit" });

const { analyze } = require(path.join(OUT, "engine/analyze.js"));
const { createContractReference } = require(path.join(OUT, "engine/adapter.js"));
const { casDataToPortfolio } = require(path.join(OUT, "ingest/cas.js"));
const { parseCamsDetailed } = require(path.join(OUT, "cas/cams.js"));
const { linesFromItems } = require(path.join(OUT, "cas/lines.js"));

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
  const pdfFile = process.argv[2];
  const asOf = process.argv[3] || "2026-10-31";
  const timings = {};
  let mark = performance.now();
  const bundle = JSON.parse(readFileSync(path.join(WEB, "public/reference/latest.json"), "utf8"));
  timings.reference_json_parse = Math.round(performance.now() - mark);
  const expandedDatasets = {};
  for (const [name, table] of Object.entries(bundle.datasets)) {
    expandedDatasets[name] = table.rows.map((row) =>
      Object.fromEntries(table.columns.map((column, i) => [column, row[i]])));
  }
  const reference = createContractReference({
    month: bundle.month,
    benchmark: bundle.benchmark,
    ...expandedDatasets,
  });

  mark = performance.now();
  const { getDocument } = await import("pdfjs-dist/legacy/build/pdf.mjs");
  const bytes = new Uint8Array(readFileSync(pdfFile));
  let pdf = null;
  for (const password of passwords()) {
    try { pdf = await getDocument({ data: bytes, password, useSystemFonts: true }).promise; break; } catch {}
  }
  if (!pdf) throw new Error("no configured password opened that PDF");
  const pages = [];
  for (let pageNo = 1; pageNo <= pdf.numPages; pageNo += 1) {
    const page = await pdf.getPage(pageNo);
    const content = await page.getTextContent();
    pages.push(linesFromItems(content.items, pageNo));
  }

  timings.pdfjs_extract = Math.round(performance.now() - mark);

  mark = performance.now();
  const casData = parseCamsDetailed(pages, "CAMS");
  timings.cams_parse = Math.round(performance.now() - mark);

  mark = performance.now();
  const portfolio = casDataToPortfolio(casData, reference, { valuationDate: asOf });
  timings.ingest = Math.round(performance.now() - mark);

  mark = performance.now();
  const result = analyze(portfolio, reference);
  timings.analyze = Math.round(performance.now() - mark);

  console.log(JSON.stringify({
    timings_ms: timings,
    raw_close: casData.folios.flatMap((f) => f.schemes.map((s) => s.close)),
    txns: portfolio.schemes.flatMap((s) => s.transactions.map((t) => [t.date, t.kind, t.amount, t.units])),
    closing_lines: (() => {
      const all = pages.flatMap((p) => p);
      const i = all.findIndex((l) => l.text.includes("(549.87)"));
      return all.slice(Math.max(0, i - 3), i + 5).map((l) => `${l.page}:${l.baseline.toFixed(1)}:${l.text.slice(0, 80)}`);
    })(),
    portfolio: portfolio.schemes.map((s) => ({
      scheme_id: s.scheme_id,
      plan: s.plan,
      units: s.closing_units,
      nav: s.nav,
      value: s.value,
      n_txns: s.transactions.length,
      net_invested: s.transactions.reduce((sum, t) => {
        const positive = ["redemption", "switch_out", "dividend_payout"].includes(t.kind);
        return sum + (positive ? t.amount : -t.amount);
      }, 0),
    })),
    as_of: result.as_of,
    source: result.source,
    n_schemes: result.n_schemes,
    stats: result.stats,
    overall: result.overall,
    tier: result.tier,
    archetype: result.archetype,
    composition: result.composition,
    xirr: result.analytics.xirr,
    excess_return: result.analytics.excess_return,
    warnings_count: result.warnings.length,
    data_needs_count: result.data_needs.length,
  }, sortKeys()));
}

function sortKeys() {
  return (key, value) => (value && typeof value === "object" && !Array.isArray(value))
    ? Object.fromEntries(Object.entries(value).sort(([a], [b]) => a.localeCompare(b)))
    : value;
}

main().catch((error) => {
  console.error(String(error?.message || error));
  process.exitCode = 1;
});
