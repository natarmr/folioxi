// Dev-only: aggregate-only CDSL browser-path parity harness.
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
const { portfolioFromCdslCas } = require(path.join(OUT, "ingest/cdsl.js"));
const { parseCdsl } = require(path.join(OUT, "cas/cdsl.js"));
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
  const compact = JSON.parse(readFileSync(path.join(WEB, "public/reference/latest.json"), "utf8"));
  const datasets = {};
  for (const [name, table] of Object.entries(compact.datasets)) {
    datasets[name] = table.rows.map((row) => Object.fromEntries(table.columns.map((c, i) => [c, row[i]])));
  }
  const reference = createContractReference({ month: compact.month, benchmark: compact.benchmark, ...datasets });

  const { getDocument } = await import("pdfjs-dist/legacy/build/pdf.mjs");
  const bytes = new Uint8Array(readFileSync(process.argv[2]));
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
  const debug = { skipped: {}, examples: {} };
  const cas = parseCdsl(pages, "CDSL", debug);
  console.error(JSON.stringify({ pageLines: pages.map((p) => p.length), debug: debug.skipped, examples: debug.examples }));
  const portfolio = portfolioFromCdslCas(cas, reference, process.argv[3] || "2026-10-31");
  const result = analyze(portfolio, reference);
  console.log(JSON.stringify({
    funds: portfolio.schemes.map((s) => ({ scheme_id: s.scheme_id, units: s.closing_units, value: s.value })),
    stats: result.stats,
    overall: result.overall,
    tier: result.tier,
    archetype: result.archetype,
    warnings_count: result.warnings.length,
    mf_count: cas.accounts.reduce((n, a) => n + a.mutual_funds.length, 0),
    equity_count: cas.accounts.reduce((n, a) => n + a.equities.length, 0),
  }));
}

main().catch((error) => { console.error(String(error?.message || error)); process.exitCode = 1; });
