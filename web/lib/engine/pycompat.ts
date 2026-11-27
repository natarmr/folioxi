// Small compatibility helpers for the few places where Python semantics are
// observable in output strings or rounded scores. Pure and dependency-free.

/** Python `round(x)` with ndigits=None: nearest integer, ties to even. */
export function pyRound(x: number): number {
  if (!Number.isFinite(x)) return NaN;
  const floor = Math.floor(x);
  const diff = x - floor;
  if (diff < 0.5) return floor;
  if (diff > 0.5) return floor + 1;
  return floor % 2 === 0 ? floor : floor + 1;
}

/** Python `str(value)` for the None-like values that appear in note strings. */
export function pyStr(value: unknown): string {
  if (value === null || value === undefined) return "None";
  if (value === true) return "True";
  if (value === false) return "False";
  return String(value);
}

/** Python `f"{value:.0%}"` (round-half-even on the multiplied value). */
export function formatPercent0(value: number): string {
  return `${pyRound(value * 100)}%`;
}
