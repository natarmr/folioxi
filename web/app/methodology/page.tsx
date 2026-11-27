"use client";

import { useState } from "react";
import Link from "next/link";
import { glossary, stats, type StatExplainer } from "@/lib/methodology-data";

const midpoint = Math.ceil(glossary.length / 2);
const glossaryA = glossary.slice(0, midpoint);
const glossaryB = glossary.slice(midpoint);

const pages = [
  { label: "STATS 01", title: "The six stats", sub: "Diversification, returns and fees" },
  { label: "STATS 02", title: "The six stats", sub: "Concentration, discipline and risk" },
  { label: "RATING", title: "Rating & limits", sub: "How the overall score is built" },
  { label: "TERMS A–M", title: "Glossary", sub: "A to M" },
  { label: "TERMS N–Z", title: "Glossary", sub: "N to Z" },
];

function StatPanel({ stat }: { stat: StatExplainer }) {
  return (
    <article className="hud-panel stat-panel">
      <div className="hud-panel-head">
        <span className="hud-code">{stat.code}</span>
        <h3>{stat.name}</h3>
      </div>
      <div className="hud-explain"><span className="hud-explain-key">PLAIN LANGUAGE</span><p>{stat.plain}</p></div>
      <div className="hud-explain"><span className="hud-explain-key">INPUTS</span><p>{stat.input}</p></div>
      <div className="hud-explain"><span className="hud-explain-key">FORMULA</span><p>{stat.formula}</p></div>
      <div className="hud-explain hud-explain-warn"><span className="hud-explain-key">READ THIS TOO</span><p>{stat.caveat}</p></div>
    </article>
  );
}

function GlossaryPanel({ entries }: { entries: Array<[string, string]> }) {
  return (
    <div className="hud-glossary">
      {entries.map(([term, definition]) => (
        <article className="hud-term" key={term}>
          <b>{term}</b>
          <p>{definition}</p>
        </article>
      ))}
    </div>
  );
}

const tiers: Array<[string, string]> = [
  ["BRONZE", "0–39"],
  ["SILVER", "40–59"],
  ["GOLD", "60–79"],
  ["ICON", "80–99"],
];

export default function MethodologyPage() {
  const [page, setPage] = useState(0);
  const go = (next: number) => setPage(Math.max(0, Math.min(pages.length - 1, next)));
  const current = pages[page];

  return (
    <main className="methodology hud-shell">
      <header className="methodology-head">
        <Link href="/" className="methodology-back">← RETURN TO CARD</Link>
        <p className="methodology-eyebrow">SYSTEM // METHOD &amp; GLOSSARY</p>
        <h1>What every number means<span>.</span></h1>
        <p className="methodology-lede">Plain language first, exact formulas underneath. Descriptive statistics only — never buy or sell advice.</p>
      </header>

      <nav className="hud-tabs" aria-label="Methodology pages">
        {pages.map((item, index) => (
          <button
            key={item.label}
            type="button"
            className={`hud-tab ${index === page ? "active" : ""}`}
            aria-current={index === page ? "page" : undefined}
            onClick={() => go(index)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      <section className="hud-content" aria-live="polite">
        <div className="hud-content-head">
          <span className="hud-counter">{String(page + 1).padStart(2, "0")} / {String(pages.length).padStart(2, "0")}</span>
          <div>
            <h2>{current.title}</h2>
            <p>{current.sub}</p>
          </div>
        </div>

        {page === 0 && (
          <div className="hud-grid">
            {stats.slice(0, 3).map((stat) => <StatPanel key={stat.code} stat={stat} />)}
          </div>
        )}

        {page === 1 && (
          <div className="hud-grid">
            {stats.slice(3).map((stat) => <StatPanel key={stat.code} stat={stat} />)}
          </div>
        )}

        {page === 2 && (
          <div className="hud-grid">
            <article className="hud-panel">
              <div className="hud-panel-head"><span className="hud-code">Σ</span><h3>Overall rating</h3></div>
              <div className="hud-explain"><span className="hud-explain-key">WEIGHTS</span><p>DIV 15%, RET 20%, FEE 15%, CON 15%, DSC 15%, RSK 20%. Missing stats are dropped and the remaining weights renormalised, so a blank never silently becomes a zero.</p></div>
              <div className="hud-explain"><span className="hud-explain-key">FORMULA</span><p>overall = round(Σ weight × stat ÷ Σ available weights), an integer from 0 to 99.</p></div>
              <div className="hud-explain"><span className="hud-explain-key">ARCHETYPE</span><p>First matching label wins: All-Rounder (all six ≥ 60 and overall ≥ 75), Overlapper (DIV &lt; 40, 3+ funds), Index Hugger (≥ half index funds), Rollercoaster (RSK &lt; 40), Concentrator (CON &lt; 40), Fee Payer (FEE &lt; 60), Underperformer (RET &lt; 40), SIP Machine (DSC ≥ 85), else The Mixed Bag.</p></div>
            </article>
            <article className="hud-panel">
              <div className="hud-panel-head"><span className="hud-code">◈</span><h3>Tier bands</h3></div>
              <div className="hud-tiers">
                {tiers.map(([tier, range]) => (
                  <div className="hud-tier" key={tier}><b>{tier}</b><span>{range}</span></div>
                ))}
              </div>
              <p className="hud-footnote">A separate composition tag keeps the index signal visible even when a healthy portfolio is labelled All-Rounder.</p>
            </article>
            <article className="hud-panel hud-panel-wide">
              <div className="hud-panel-head"><span className="hud-code">!</span><h3>What we cannot calculate (yet)</h3></div>
              <ul className="hud-limits">
                <li>Holdings-only statements have no dated transactions, so RET and DSC stay blank.</li>
                <li>RSK uses today's basket at constant weights. It is not the risk of your historical account — past unit balances are not in the reference data.</li>
                <li>Unmapped schemes are listed, never silently dropped, and contribute nothing to the stats.</li>
                <li>These numbers are descriptive statistics on a given date. They are not promised returns and not advice.</li>
              </ul>
            </article>
          </div>
        )}

        {page === 3 && <GlossaryPanel entries={glossaryA} />}
        {page === 4 && <GlossaryPanel entries={glossaryB} />}
      </section>

      <nav className="hud-pager" aria-label="Methodology pagination">
        <button type="button" className="hud-pager-btn" onClick={() => go(page - 1)} disabled={page === 0}>← PREV</button>
        <span className="hud-pager-label">{current.label}</span>
        <button type="button" className="hud-pager-btn" onClick={() => go(page + 1)} disabled={page === pages.length - 1}>NEXT →</button>
      </nav>

      <footer className="methodology-foot">
        <Link href="/">← RETURN TO CARD</Link>
        <span>Privacy first: your CAS and its password stay in your browser.</span>
      </footer>
    </main>
  );
}
