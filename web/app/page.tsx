"use client";

import { useEffect, useRef, useState } from "react";
import PlayerCard, { type PreviewOverrides } from "@/components/PlayerCard";
import HoloPlayerCard from "@/components/HoloPlayerCard";
import ReportView from "@/components/ReportView";
import Prism from "@/components/Prism";
import Grainient from "@/components/Grainient";
import LatticeLoader from "@/components/LatticeLoader";
import { safeResult } from "@/lib/pii";
import { prismColors, tierFor } from "@/lib/tiers";
import type { Result, StatCode } from "@/lib/types";
import Link from "next/link";
import { parseCasPdf } from "@/lib/cas";
import { casDataToPortfolio, portfolioFromCdslCas } from "@/lib/ingest";
import { analyze } from "@/lib/engine";
import { createContractReference, type ContractBundle } from "@/lib/engine/adapter";
import { expandBundle, type CompactBundle } from "@/lib/reference";

const FAN: PreviewOverrides[] = [
  { overall: 92, archetype: "Compounder", composition: "equity", n_schemes: 3,
    stats: { RET: 94, RSK: 81, DIV: 62, FEE: 88, CON: 71, DSC: 90 } },
  { overall: 84, archetype: "All-Rounder", composition: "mixed", n_schemes: 4,
    stats: { RET: 99, RSK: 99, DIV: 70, FEE: 66, CON: 67, DSC: 92 } },
  { overall: 68, archetype: "Steady Hand", composition: "debt", n_schemes: 2,
    stats: { RET: 62, RSK: 91, DIV: 74, FEE: 82, CON: 69, DSC: 86 } },
];

function withPreview(result: Result, preview: PreviewOverrides): Result {
  return {
    ...result,
    overall: preview.overall ?? result.overall,
    archetype: preview.archetype ?? result.archetype,
    composition: preview.composition ?? result.composition,
    n_schemes: preview.n_schemes ?? result.n_schemes,
    stats: { ...result.stats, ...preview.stats } as Record<StatCode, number | null>,
  };
}

export default function Home() {
  const [result, setResult] = useState<Result | null>(null);
  const [sample, setSample] = useState<Result | null>(null);
  const [view, setView] = useState<"intake" | "report">("intake");
  const [status, setStatus] = useState("");
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [parseStep, setParseStep] = useState("");
  const [loadedInfo, setLoadedInfo] = useState<string | null>(null);
  const bundleRef = useRef<ContractBundle | null>(null);
  const [dataStamp, setDataStamp] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [loaderStatus, setLoaderStatus] = useState<"working" | "done" | "error" | null>(null);
  const loaderTimerRef = useRef<number | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const showLoader = (next: "working" | "done" | "error" | null) => {
    if (loaderTimerRef.current !== null) window.clearTimeout(loaderTimerRef.current);
    loaderTimerRef.current = null;
    setLoaderStatus(next);
    if (next === "done" || next === "error") {
      loaderTimerRef.current = window.setTimeout(() => setLoaderStatus(null), 2600);
    }
  };

  useEffect(() => () => {
    if (loaderTimerRef.current !== null) window.clearTimeout(loaderTimerRef.current);
  }, []);

  useEffect(() => {
    let alive = true;
    fetch("/reference/index.json")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((index: { source_month?: string; nav_asof?: string; generated_at?: string }) => {
        if (!alive) return;
        const month = index.source_month ?? "?";
        const nav = index.nav_asof ?? "?";
        const age = index.nav_asof
          ? Math.round((Date.now() - new Date(`${index.nav_asof}T00:00:00Z`).getTime()) / 86_400_000)
          : null;
        const stale = age !== null && age > 45;
        setDataStamp(`DATA ${month} · NAV ${nav}${stale ? ` · ${age} DAYS OLD` : ""}`);
      })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    let alive = true;
    fetch("/sample-result.json")
      .then((r) => r.text())
      .then((text) => { if (alive) setSample(safeResult(text) as Result); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  const accept = (parsed: unknown) => {
    setResult(parsed as Result);
    setError(false);
    setStatus("Card ready on the side — click it for the breakdown.");
  };

  const fail = (message: string) => { setError(true); setStatus(message); };

  // Public reference data is a same-origin static asset. It is fetched once,
  // held in memory for this tab only, and never written to storage.
  const getReference = async () => {
    if (!bundleRef.current) {
      const response = await fetch("/reference/latest.json");
      if (!response.ok) throw new Error("reference-unavailable");
      const compact = await response.json() as CompactBundle;
      const bundle = expandBundle(compact);
      bundleRef.current = {
        month: bundle.month,
        benchmark: bundle.benchmark,
        ...bundle.datasets,
      } as unknown as ContractBundle;
    }
    return createContractReference(bundleRef.current);
  };

  const monthEnd = (month: string) => {
    const [year, mon] = month.split("-").map(Number);
    const day = new Date(Date.UTC(year, mon, 0)).getUTCDate();
    return `${month}-${String(day).padStart(2, "0")}`;
  };

  // Let React paint the current step before a synchronous heavy block.
  const paint = () => new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));

  const submitFile = async (file: File) => {
    setBusy(true);
    setStatus("");
    setError(false);
    setLoadedInfo(null);
    setParseStep("");
    try {
      if (/\.json$/i.test(file.name) || file.type === "application/json") {
        accept(safeResult(await file.text()));
        setLoadedInfo("Card JSON loaded — no CAS parsing needed.");
        return;
      }
      if (!password) {
        throw new Error("Enter the CAS password first. It stays in this tab.");
      }
      const started = performance.now();
      showLoader("working");
      setParseStep("Loading public reference data…");
      await paint();
      const reference = await getReference();

      setParseStep("Reading your PDF in this browser…");
      await paint();
      const bytes = new Uint8Array(await file.arrayBuffer());

      setParseStep("Extracting text and transactions — this is the slow part…");
      await paint();
      const cas = await parseCasPdf(bytes, password);
      const isHoldingsOnly = !("folios" in cas);
      const schemes = isHoldingsOnly
        ? cas.accounts.reduce((n, a) => n + a.mutual_funds.length, 0)
        : cas.folios.reduce((n, f) => n + f.schemes.length, 0);
      const txns = isHoldingsOnly
        ? 0
        : cas.folios.reduce(
          (n, f) => n + f.schemes.reduce((m, s) => m + s.transactions.length, 0), 0,
        );

      setParseStep(
        isHoldingsOnly
          ? `Parsed ${schemes} holdings. Matching and scoring…`
          : `Parsed ${schemes} funds and ${txns} transactions. Matching and scoring…`,
      );
      await paint();
      const asOf = monthEnd(bundleRef.current?.month ?? "2026-10");
      const portfolio = isHoldingsOnly
        ? portfolioFromCdslCas(cas, reference, asOf)
        : casDataToPortfolio(cas, reference, { valuationDate: asOf });
      const result = analyze(portfolio, reference);
      // PII gate before React state, exactly like the JSON path.
      accept(safeResult(JSON.stringify(result)));
      const seconds = ((performance.now() - started) / 1000).toFixed(1);
      const safeName = file.name.replace(/\d+/g, "#");
      setLoadedInfo(
        `${safeName} · parsed in your browser in ${seconds}s · ${schemes} funds · `
        + (isHoldingsOnly ? "holdings-only statement" : `${txns} transactions`),
      );
      setPassword("");
      showLoader("done");
    } catch (e) {
      // Never echo parser errors: they can quote CAS text. Only our own
      // user-facing messages are safe to display.
      const raw = e instanceof Error ? e.message : "";
      const safe = ["Enter the CAS password", "Only CAMS / KFintech", "not a detailed CAS", "This CDSL statement", "Reference data unavailable"]
        .find((prefix) => raw.startsWith(prefix));
      fail(safe ?? "CAS could not be analysed in this browser. Check the password and file type.");
      setParseStep("");
      showLoader("error");
    } finally {
      setBusy(false);
    }
  };

  const loadSample = async () => {
    if (!sample) { fail("Sample is still loading — try again in a moment."); return; }
    accept(sample);
  };

  const tier = result ? tierFor(result.overall) : "icon";

  return (
    <div className="app" data-tier={tier}>
      {/* One Prism instance for the whole session: it compiles its shaders and
          allocates the WebGL context at page load, then is simply revealed
          when the report opens. No shader/first-frame lag during the walkout. */}
      <div className={`prism-layer ${view === "report" ? "visible" : ""}`} aria-hidden="true">
        <Prism
          animationType="rotate"
          height={3.5}
          baseWidth={5.5}
          scale={3.6}
          glow={0.85}
          colors={prismColors(tier)}
          hueShift={0}
          colorFrequency={1}
          saturation={1.5}
          interactive={view === "report"}
          hoverStrength={2}
          resolution={0.5}
          timeScale={view === "report" ? 0.4 : 0}
          noise={view === "report" ? 0.04 : 0}
          intro={false}
          style={{ position: "absolute", inset: 0 }}
        />
      </div>

      <div className="backdrop" aria-hidden="true">
        <Grainient
          colors={["#02001e", "#071433", "#0b3b2c", "#1f7a4d", "#e9cc74"]}
          angle={55}
          flow={0.8}
          silk={0.35}
          grainAmount={0.08}
          speed={0.6}
          stir={0.8}
          intro
          style={{ position: "absolute", inset: 0 }}
        />
      </div>

      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 64 72" role="presentation">
              <path d="M5 4 H59 V51 L32 69 L5 51 Z" fill="none" stroke="currentColor" strokeWidth="4" strokeLinejoin="round" />
              <text x="32" y="36" textAnchor="middle" fontFamily="var(--font-sans)" fontWeight="800" fontSize="30" fill="currentColor">99</text>
              <text x="32" y="57" textAnchor="middle" fontFamily="var(--font-sans)" fontWeight="800" fontSize="14" fill="#f4f0e8">XI</text>
            </svg>
          </div>
          <div>
            <h1>FOLIO<span className="brand-xi">XI</span></h1>
            <p>every portfolio gets a rating</p>
          </div>
        </div>
        <div className="topbar-meta">
          {dataStamp && <span className="data-stamp">{dataStamp}</span>}
          <Link href="/methodology" className="topbar-method">HOW IT WORKS</Link>
        </div>
      </header>

      {view === "intake" ? (
        <main className="view intake">
          <div className="intake-grid">
            <div className="hero">
              <div className="hero-eyebrow"><b>CAS PDF</b><i>×</i><em>FIFA CARD</em></div>
              <h2>GET RATED<span>.</span></h2>
              <p>Turn your mutual-fund statements into a player card, scored from real holdings, returns and SIP discipline.</p>

              <input
                ref={fileRef}
                type="file"
                accept=".pdf,.json,application/pdf,application/json"
                hidden
                onChange={(e) => { const f = e.target.files?.[0]; if (f) void submitFile(f); e.target.value = ""; }}
              />
              <div
                className={`dropzone ${dragging ? "dragging" : ""}`}
                role="button"
                tabIndex={0}
                aria-label="Add a CAS PDF or Result JSON"
                onClick={() => fileRef.current?.click()}
                onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileRef.current?.click(); } }}
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => { e.preventDefault(); setDragging(false); const f = e.dataTransfer.files?.[0]; if (f) void submitFile(f); }}
              >
                <div>
                  <strong>{busy ? "ANALYZING…" : "DROP YOUR CAS PDF"}</strong>
                  <small>or click to choose a PDF or Result JSON</small>
                </div>
              </div>

              <div className="password-field" style={{ margin: "14px 0", fontSize: 11, width: "min(320px, 100%)" }}>
                <label htmlFor="cas-password" style={{ display: "block", marginBottom: 6, opacity: 0.8 }}>
                  CAS password — used in this tab only, never sent anywhere
                </label>
                <div style={{ position: "relative" }}>
                  <input
                    id="cas-password"
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Password from your CAS email"
                    autoComplete="off"
                    style={{ width: "100%", padding: "13px 42px 13px 14px", fontSize: 13, boxSizing: "border-box", borderRadius: 6, border: "1px solid rgba(255,255,255,.25)", background: "rgba(0,0,0,.35)", color: "inherit" }}
                  />
                  <button
                    className="password-eye"
                    type="button"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    aria-pressed={showPassword}
                    title={showPassword ? "Hide password" : "Show password"}
                    onClick={() => setShowPassword((v) => !v)}
                    style={{ position: "absolute", right: 6, top: "50%", transform: "translateY(-50%)", background: "none", border: 0, color: "inherit", cursor: "pointer", padding: 8, fontSize: 17, lineHeight: 1 }}
                  >
                    {showPassword ? "◌" : "◉"}
                  </button>
                </div>
              </div>

              <div className="hero-actions">
                <button className="btn-primary" type="button" onClick={() => void loadSample()} disabled={busy}>SCOUT SAMPLE</button>
              </div>

              {busy && parseStep && (
                <p className="status" role="status" aria-live="polite" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span aria-hidden="true" className="spinner" style={{ width: 12, height: 12, border: "2px solid currentColor", borderRightColor: "transparent", borderRadius: "50%", display: "inline-block", animation: "spin 0.8s linear infinite" }} />
                  {parseStep}
                </p>
              )}
              {loadedInfo && !busy && (
                <p className="status" role="status" aria-live="polite" style={{ opacity: 0.85 }}>
                  ✓ {loadedInfo}
                </p>
              )}
              {status && <p className={`status ${error ? "error" : ""}`} role="status">{status}</p>}

              <button
                type="button"
                onClick={() => fileRef.current?.click()}
                disabled={busy}
                style={{ marginTop: 10, background: "none", border: 0, padding: 0, color: "inherit", opacity: 0.65, cursor: "pointer", fontSize: 11, textDecoration: "underline" }}
              >
                Already have a PII-free Result JSON? Load it instead
              </button>
              {loaderStatus && (
                <div className="loader-row">
                  <LatticeLoader
                    status={loaderStatus}
                    label="Parsing CAS"
                    doneLabel="Done in"
                    errorLabel="Failed after"
                    pattern="orbit"
                    grid={3}
                    shape="round"
                    color="var(--brand)"
                    doneColor="#39d353"
                    errorColor="#ff6b6b"
                    cellSize={6}
                    gap={2}
                    fontSize={13}
                    step={90}
                    idleOpacity={0.18}
                    glow
                    glowColor="#39d353"
                    showTimer
                  />
                </div>
              )}
              <div className="hero-foot"><b>{result ? result.overall : "—"}</b> your rating</div>
            </div>

            <div className="fan-wrap">
              <div className="fan-ring" aria-hidden="true" />
              <div className="fan-ninety" aria-hidden="true">99</div>
              {result ? (
                <div className="generated-wrap" role="button" tabIndex={0}
                     onClick={() => setView("report")}
                     onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setView("report"); } }}>
                  <div className="card-holder holo">
                    <HoloPlayerCard result={result} width={300} style={{ width: "100%" }} />
                  </div>
                  <span className="generated-hint">CLICK ON THE CARD ↗</span>
                </div>
              ) : (
                <div className="fan-stage">
                  {sample && FAN.map((preview, i) => (
                    <div
                      key={i}
                      className="fan-card"
                      style={{
                        zIndex: 40 - i * 5,
                        transform: `translateX(-50%) translate(${(i - 1) * 178}px, ${Math.abs(i - 1) * 26}px) rotate(${(i - 1) * 8}deg)`,
                      }}
                      role="button"
                      tabIndex={0}
                      onClick={() => { setResult(withPreview(sample, preview)); setView("report"); }}
                      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setResult(withPreview(sample, preview)); setView("report"); } }}
                    >
                      <PlayerCard result={sample} preview={preview} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </main>
      ) : (
        result && <ReportView result={result} onBack={() => setView("intake")} />
      )}
    </div>
  );
}
