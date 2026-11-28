"use client";

import { useCallback, useEffect, useState } from "react";
import HoloPlayerCard from "./HoloPlayerCard";
import DetailSheet from "./DetailSheet";
import type { Result } from "@/lib/types";
import { inr, pct } from "@/lib/format";
import Link from "next/link";

type Phase = "walkout" | "settled" | "stats";

export default function ReportView({ result, onBack }: { result: Result; onBack: () => void }) {
  const [phase, setPhase] = useState<Phase>("walkout");
  const [detailOpen, setDetailOpen] = useState(false);
  const closeDetail = useCallback(() => setDetailOpen(false), []);

  // Card arrives large, shrinks to its resting size, then the surrounding
  // stats panels arrive. Prism mounts underneath from the first frame and
  // stays for the whole report.
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setPhase("stats");
      return;
    }
    const a = window.setTimeout(() => setPhase("settled"), 220);
    const b = window.setTimeout(() => setPhase("stats"), 1150);
    return () => { window.clearTimeout(a); window.clearTimeout(b); };
  }, []);

  const stars = (score: number | null | undefined) =>
    score === null || score === undefined ? "—" : "★".repeat(Math.max(1, Math.min(5, Math.round(score / 20)))) + "☆".repeat(5 - Math.max(1, Math.min(5, Math.round(score / 20))));

  return (
    <>
      <section className={`view report ${phase === "stats" ? "show-stats" : ""}`} aria-label="Portfolio report">
        <div className="report-top">
          <button className="back-btn" onClick={onBack}>← BACK</button>
          <Link href="/methodology" className="report-method-link">HOW IT WORKS</Link>
        </div>

        <div className="report-head">
          <div className="grade-stamp"><b>{result.overall}</b><small>{result.tier}</small></div>
          <div className="report-identity">
            <h3>{result.archetype}</h3>
            <div className="chips">
              <span className="chip">PORTFOLIO</span>
              <span className="chip gold">{result.composition}</span>
              <span className="chip plain">{result.n_schemes} funds · {result.as_of}</span>
            </div>
            <p className="verdict"><b>{result.tier.toUpperCase()} CARD</b>Scored from real holdings, returns and SIP discipline. Open the card for the full breakdown.</p>
          </div>
        </div>

        <div className="report-grid">
          <div className="report-col-side left">
            <section className="panel">
              <div className="panel-title"><i /><h4>ATTRIBUTES</h4></div>
              <div className="kv"><span>Fund quality</span><b>{stars(result.stats.RET)}</b></div>
              <div className="kv"><span>Cost control</span><b>{stars(result.stats.FEE)}</b></div>
              <div className="kv"><span>SIP consistency</span><b>{stars(result.stats.DSC)}</b></div>
              <div className="kv"><span>Style</span><b>{result.source}</b></div>
            </section>
            <section className="panel">
              <div className="panel-title"><i /><h4>PLAYSTYLES</h4></div>
              <div className="kv"><span>Diversification</span><b>{result.stats.DIV ?? "—"}</b></div>
              <div className="kv"><span>Concentration</span><b>{result.stats.CON ?? "—"}</b></div>
              <div className="kv"><span>Volatility</span><b>{result.stats.RSK ?? "—"}</b></div>
            </section>
          </div>

          <div className="report-col-mid">
            <div className={`card-stage ${phase !== "walkout" ? "settled" : ""}`}>
              <div className="card-holder holo" role="button" tabIndex={0} aria-label="Open detailed analysis"
                   onClick={() => setDetailOpen(true)}
                   onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setDetailOpen(true); } }}>
                <HoloPlayerCard result={result} width={300} style={{ width: "100%" }} />
              </div>
            </div>
            <div className="actions">
              <div className="action-row">
                <button className="action small" type="button" title="Back to intake" onClick={onBack}>↩ BACK TO INTAKE</button>
              </div>
            </div>
          </div>

          <div className="report-col-side right">
            <section className="panel">
              <div className="panel-title"><i /><h4>SCOUTING METRICS</h4></div>
              <div className="metric"><div className="metric-top"><span>XIRR</span><small>{pct(result.analytics.xirr.rate)}</small><b>{result.stats.RET ?? "—"}</b></div><div className="bar"><i style={{ width: `${result.stats.RET ?? 0}%` }} /></div></div>
              <div className="metric"><div className="metric-top"><span>Excess vs index</span><small>{pct(result.analytics.excess_return)}</small><b>—</b></div><div className="bar"><i style={{ width: "80%" }} /></div></div>
              <div className="metric"><div className="metric-top"><span>Annual fee drag</span><small>{inr(result.analytics.fees.annual_cost_inr)}</small><b>{result.stats.FEE ?? "—"}</b></div><div className="bar"><i style={{ width: `${result.stats.FEE ?? 0}%` }} /></div></div>
              <div className="metric"><div className="metric-top"><span>Top-10 exposure</span><small>{pct(result.analytics.concentration.top10_share)}</small><b>{result.stats.CON ?? "—"}</b></div><div className="bar"><i style={{ width: `${result.stats.CON ?? 0}%` }} /></div></div>
            </section>
          </div>
        </div>
      </section>

      {detailOpen && <DetailSheet result={result} onClose={closeDetail} />}
    </>
  );
}
