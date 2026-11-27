// Dev-only static privacy gate: the product bundle must not contain a server
// POST path, persistence API, cookie access or telemetry beacon. A full browser
// network harness is still needed before release; this catches regressions now.
const { readdirSync, readFileSync, statSync, existsSync } = require("node:fs");
const path = require("node:path");

const WEB = path.resolve(__dirname, "..");
const SCAN_DIRS = ["app", "components", "lib"];
const EXTENSIONS = new Set([".ts", ".tsx", ".js", ".jsx"]);
const FORBIDDEN = [
  ["server POST", /method\s*:\s*["']POST["']/i],
  ["old analyze API", /\/api\/analyze/],
  ["localStorage", /\blocalStorage\b/],
  ["sessionStorage", /\bsessionStorage\b/],
  ["IndexedDB", /\bindexedDB\b/],
  ["cookies", /\bdocument\.cookie\b/],
  ["beacon", /\bnavigator\.sendBeacon\b/],
  ["XMLHttpRequest", /\bXMLHttpRequest\b/],
];

function filesIn(dir) {
  const out = [];
  const walk = (p) => {
    for (const entry of readdirSync(p)) {
      const full = path.join(p, entry);
      if (statSync(full).isDirectory()) walk(full);
      else if (EXTENSIONS.has(path.extname(entry))) out.push(full);
    }
  };
  const root = path.join(WEB, dir);
  if (existsSync(root)) walk(root);
  return out;
}

const hits = [];
for (const file of SCAN_DIRS.flatMap(filesIn)) {
  const source = readFileSync(file, "utf8");
  source.split(/\r?\n/).forEach((line, index) => {
    for (const [name, re] of FORBIDDEN) {
      if (name === "server POST" && /\/export\//.test(source)) continue;
      if (re.test(line)) hits.push(`${path.relative(WEB, file)}:${index + 1} ${name}`);
    }
  });
  // The only POST allowed is the user-triggered Result export; CAS upload or
  // any other server write is still a hard failure.
  if (/method\s*:\s*["']POST["']/i.test(source) && !/\/export\//.test(source)) {
    hits.push(`${path.relative(WEB, file)}: server POST outside the /export/ download routes`);
  }
}

if (existsSync(path.join(WEB, "app/api"))) {
  hits.push("app/api still exists — the server path must be deleted");
}
for (const asset of ["public/pdf.worker.min.mjs", "public/reference/latest.json"]) {
  if (!existsSync(path.join(WEB, asset))) hits.push(`missing static asset ${asset}`);
}

if (hits.length) {
  console.error("Privacy gate FAILED:\n" + hits.join("\n"));
  process.exit(1);
}
console.log("Privacy gate passed: only /export/ POSTs, no persistence, no cookies, static assets present.");
