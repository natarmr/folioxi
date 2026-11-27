"use client";

import { useEffect, useRef } from "react";
import type { Result } from "@/lib/types";
import { inr, num, pct } from "@/lib/format";

export default function DetailSheet({ result, onClose }: { result: Result; onClose: () => void }) {
  const panelRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const a = result.analytics;

  useEffect(() => {
    panelRef.current?.scrollTo({ top: 0 });
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const sectors = a.concentration.sectors.slice(0, 6);
  const maxSector = Math.max(1, ...sectors.map((s) => s.exposure));
  const notes = [
    ...result.warnings,
    ...result.data_needs.map((d) => `Data need: ${d}`),
    "RSK describes the current basket at constant weights, not the volatility of your historical account.",
    ...result.unmapped_schemes.map((u) => `Unmapped: ${u.scheme_name} — ${u.reason}`),
  ];

  return (
    <div className="overlay" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="sheet" ref={panelRef} role="dialog" aria-modal="true" aria-labelledby="detail-title">
        <div className="sheet-head">
          <div>
            <h2 id="detail-title">PORTFOLIO BREAKDOWN</h2>
            <p>{result.archetype} · {result.source} · {result.n_schemes} funds · as of {result.as_of}</p>
          </div>
          <button className="close-btn" ref={closeRef} onClick={onClose} aria-label="Close">✕</button>
        </div>

        <div className="detail-blocks">
          <section className="panel detail-panel">
            <div className="panel-title"><i /><h4>RETURNS &amp; COST</h4></div>
            <div className="kv"><span>Portfolio XIRR</span><b>{pct(a.xirr?.rate)}</b></div>
            <div className="kv"><span>Benchmark XIRR</span><b>{pct(a.benchmark?.benchmark_xirr?.rate)}</b></div>
            <div className="kv"><span>Excess return</span><b>{pct(a.excess_return)}</b></div>
            <div className="kv"><span>Weighted TER</span><b>{pct(a.fees.weighted_ter, 2)}</b></div>
            <div className="kv"><span>Annual fee drag</span><b>{inr(a.fees.annual_cost_inr)}</b></div>
          </section>

          <section className="panel detail-panel">
            <div className="panel-title"><i /><h4>RISK &amp; DISCIPLINE</h4></div>
            <div className="kv"><span>Top-10 exposure</span><b>{pct(a.concentration.top10_share)}</b></div>
            <div className="kv"><span>Concentration (HHI)</span><b>{num(a.concentration.hhi, 3)}</b></div>
            <div className="kv"><span>SIP continuity</span><b>{pct(a.discipline.continuity)}</b></div>
            <div className="kv"><span>Installments</span><b>{a.discipline.sip_count}</b></div>
            <div className="kv"><span>Annualised volatility</span><b>{pct(a.volatility?.annualized_vol)}</b></div>
          </section>

          <section className="panel detail-panel wide">
            <div className="panel-title"><i /><h4>FUNDS IN THE PORTFOLIO</h4></div>
            <div className="hud-table">
              <div className="hud-row hud-head">
                <span>Fund</span><span>Plan</span><span>Value</span><span>TER</span><span>Annual cost</span>
              </div>
              {a.fees.rows.map((r) => (
                <div className="hud-row" key={`${r.scheme_id}-${r.plan}`}>
                  <span className="hud-name" title={r.scheme_id}>{r.scheme_id}</span>
                  <span className="hud-meta">{r.plan}</span>
                  <span className="hud-num">{inr(r.value)}</span>
                  <span className="hud-num">{pct(r.ter, 2)}</span>
                  <span className="hud-num gold">{inr(r.annual_cost_inr)}</span>
                </div>
              ))}
            </div>
          </section>

          <section className="panel detail-panel wide">
            <div className="panel-title"><i /><h4>TOP HOLDINGS</h4></div>
            <div className="hud-table hud-stocks">
              <div className="hud-row hud-head">
                <span>Stock</span><span>ISIN</span><span>Sector</span><span>Exposure</span><span>Funds</span>
              </div>
              {a.concentration.top10_stocks.map((s) => (
                <div className="hud-row" key={s.isin}>
                  <span className="hud-name" title={s.name}>{s.name}</span>
                  <span className="hud-meta">{s.isin}</span>
                  <span className="hud-meta">{s.industry}</span>
                  <span className="hud-num gold">{pct(s.exposure)}</span>
                  <span className="hud-num">{s.fund_count}</span>
                </div>
              ))}
            </div>
          </section>

          <section className="panel detail-panel">
            <div className="panel-title"><i /><h4>SECTOR SPREAD</h4></div>
            {sectors.map((s) => (
              <div className="sector-row" key={s.sector}>
                <span>{s.sector}</span>
                <div className="bar"><i style={{ width: `${(s.exposure / maxSector) * 100}%` }} /></div>
                <b>{pct(s.exposure)}</b>
              </div>
            ))}
          </section>

          <section className="panel detail-panel">
            <div className="panel-title"><i /><h4>SCOUT NOTES</h4></div>
            {notes.map((note, i) => <div className="notice" key={i}>{note}</div>)}
          </section>
        </div>
      </div>
    </div>
  );
}
