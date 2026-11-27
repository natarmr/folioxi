// Mirrors `concentration.py`: top stocks, sectors and foreign exposure
// of the value-weighted stock basket (the CON input).

import { aggregateExposure, type AggregateStock } from "./overlap";
import type { Portfolio } from "./models";
import type { ReferenceData } from "./reference";

export interface SectorExposure {
  sector: string;
  exposure: number;
}

export interface ConcentrationResult {
  top10_share: number;
  top10_stocks: AggregateStock[];
  sectors: SectorExposure[];
  foreign_share: number;
  hhi: number;
  total_exposure: number;
  notes: string[];
}

export function concentration(portfolio: Portfolio, reference: ReferenceData): ConcentrationResult {
  const exposure = aggregateExposure(portfolio, reference);
  const all = [...exposure.values()];
  const total = all.reduce((s, x) => s + x.exposure, 0.0);
  const notes: string[] = [];
  if (total <= 0) {
    notes.push("No holdings exposure available; concentration not computable.");
    return {
      top10_share: 0.0, top10_stocks: [], sectors: [], foreign_share: 0.0,
      hhi: 0.0, total_exposure: 0.0, notes,
    };
  }

  const ordered = [...all].sort((a, b) => b.exposure - a.exposure);
  const top10 = ordered.slice(0, 10);
  const sectorSums = new Map<string, number>();
  for (const stock of all) {
    const sector = (stock.industry || "Unclassified").trim() || "Unclassified";
    sectorSums.set(sector, (sectorSums.get(sector) ?? 0.0) + stock.exposure);
  }
  const foreign = all.reduce((s, x) => s + (x.is_foreign ? x.exposure : 0.0), 0.0);
  const hhi = all.reduce((s, x) => s + (x.exposure / total) ** 2, 0.0);

  if (all.some((x) => x.industry === null)) {
    notes.push("Some holdings lack an industry label; bucketed as 'Unclassified'.");
  }
  return {
    top10_share: top10.reduce((s, x) => s + x.exposure, 0.0) / total,
    top10_stocks: top10,
    sectors: [...sectorSums.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([sector, value]) => ({ sector, exposure: value / total })),
    foreign_share: foreign / total,
    hhi,
    total_exposure: total,
    notes,
  };
}
