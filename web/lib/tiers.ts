import type { Tier } from "./types";

// Card finishes by overall rating: <60 silver, 60-70 gold, 70-80 crimson,
// 80-90 icon, 91+ blue. "bronze" is kept for legacy Result data only.
export function tierFor(overall: number): Tier {
  if (overall > 90) return "blue";
  if (overall >= 80) return "icon";
  if (overall >= 70) return "crimson";
  if (overall >= 60) return "gold";
  return "silver";
}

// Prism's light uses these as its colour bands. Green stays in every finish:
// it is the brand's "action" colour in gitfut's palette.
export const PRISM_COLORS: Record<Tier, string[]> = {
  bronze: ["#be783c", "#e0a45e", "#39d353"],
  silver: ["#c9d1d9", "#e6edf3", "#39d353"],
  gold: ["#d4af37", "#e9cc74", "#39d353"],
  crimson: ["#A80A0A", "#D41111", "#39d353"],
  icon: ["#0E7A46", "#34D399", "#6EE7B7", "#39d353"],
  blue: ["#0042A5", "#1E78D6", "#C8BFE7", "#39d353"],
};

export function prismColors(tier: string): string[] {
  return PRISM_COLORS[tier as Tier] ?? PRISM_COLORS.bronze;
}
