import type { Result, StatCode } from "@/lib/types";

// The gitfut 540×820 card geometry, driven by FolioXI's six stats.
// Positions are percentages of the card; every font size is cqw so one
// component scales from the intake fan to the report's hero card.
const STAT_CELLS: Array<{ k: StatCode; vx: number; lx: number; vy: number; ly: number }> = [
  { k: "RET", vx: 21.3, lx: 32.41, vy: 64.63, ly: 65.24 },
  { k: "RSK", vx: 56.48, lx: 67.59, vy: 64.63, ly: 65.24 },
  { k: "DIV", vx: 21.3, lx: 32.41, vy: 72.2, ly: 72.8 },
  { k: "CON", vx: 56.48, lx: 67.59, vy: 72.2, ly: 72.8 },
  { k: "FEE", vx: 21.3, lx: 32.41, vy: 79.76, ly: 80.37 },
  { k: "DSC", vx: 56.48, lx: 67.59, vy: 79.76, ly: 80.37 },
];

const H_LINES: Array<[number, number, number]> = [
  [19.44, 31.1, 10.19],
  [19.44, 40.85, 10.19],
  [16.67, 64.02, 66.67],
  [44.44, 89.63, 11.11],
];

const at = (x: number, y: number) => ({ left: `${x}%`, top: `${y}%` });
const cell = (value: number | null | undefined) =>
  value === null || value === undefined ? "—" : String(Math.round(value)).padStart(2, "0");

export type PreviewOverrides = {
  overall?: number;
  archetype?: string;
  composition?: string;
  n_schemes?: number;
  stats?: Partial<Record<StatCode, number | null>>;
};

export default function PlayerCard({ result, preview }: { result: Result; preview?: PreviewOverrides }) {
  const overall = preview?.overall ?? result.overall;
  const name = (preview?.archetype ?? result.archetype ?? "PORTFOLIO").toUpperCase();
  const composition = (preview?.composition ?? result.composition ?? "mixed").toUpperCase();
  const funds = preview?.n_schemes ?? result.n_schemes;

  return (
    <div className="fut-card" aria-label={`Portfolio card, overall ${overall}`}>
      <div className="fut-art" aria-hidden="true" />
      <div className="fut-glow" aria-hidden="true" />
      <div className="avatar-slot" aria-hidden="true">
        <div className="bottom-fade">
          <div className="top-fade">
            <div className="crest" />
          </div>
        </div>
      </div>

      {H_LINES.map(([left, top, width], i) => (
        <div key={i} className="hline" style={{ ...at(left, top), width: `${width}%` }} />
      ))}
      <div className="vline" style={{ ...at(50, 66.46), height: "20.12%" }} />

      <div className="at fut-overall" style={at(16.3, 9.76)}>{cell(overall)}</div>
      <div className="at fut-position" style={at(25, 23.78)}>PORTFOLIO</div>
      <div className="at fut-flag" style={{ ...at(17.59, 33.17), width: "14.81%", height: "5.73%" }}>{composition}</div>
      <div className="at fut-badge" style={{ ...at(19.06, 42.25), width: "11.875%", height: "7.5%" }}>{funds} FUNDS</div>
      <div className="at fut-name" style={at(50, 53.66)}>{name}</div>

      {STAT_CELLS.map((s) => {
        const value = preview?.stats?.[s.k] ?? result.stats?.[s.k];
        return (
          <div key={s.k}>
            <span className="at stat-value" style={at(s.vx, s.vy)}>{cell(value)}</span>
            <span className="at stat-label" style={at(s.lx, s.ly)}>{s.k}</span>
          </div>
        );
      })}

      <div className="fut-signature" aria-hidden="true">
        <div className="sig-left">FOLIOXI</div>
        <div className="sig-right">{result.as_of}</div>
      </div>
    </div>
  );
}
