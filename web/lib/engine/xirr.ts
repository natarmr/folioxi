// Mirrors `xirr.py`: money-weighted annualised return from dated cash flows.
// Grid bracketing + bisection is the primary solver; Newton is only an
// independent cross-check. No rate is returned without a sign change.

import { daysBetween, maxDate, minDate, type ISODate } from "./dates";

export type CashFlow = readonly [ISODate, number];

export interface XirrResult {
  rate: number | null;
  npv_at_rate: number | null;
  iterations: number;
  span_days: number;
  reason: string | null;
  notes: string[];
}

export function xirrOk(result: XirrResult): boolean {
  return result.rate !== null;
}

function emptyResult(reason: string | null, span = 0, notes: string[] = []): XirrResult {
  return { rate: null, npv_at_rate: null, iterations: 0, span_days: span, reason, notes: [...notes] };
}

const DAYS_PER_YEAR = 365.0;

const GRID: readonly number[] = [
  -0.9999, -0.99, -0.9, -0.75, -0.5, -0.25, -0.1,
  0.0, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 50.0, 100.0, 1000.0, 1e6,
];

function dayOffsets(flows: readonly CashFlow[]): { times: number[]; span: number } {
  const first = minDate(flows.map(([d]) => d))!;
  const last = maxDate(flows.map(([d]) => d))!;
  return {
    times: flows.map(([d]) => daysBetween(first, d) / DAYS_PER_YEAR),
    span: daysBetween(first, last),
  };
}

/** Net present value of dated flows at annual rate `rate`. */
export function npv(rate: number, flows: readonly CashFlow[]): number {
  if (!flows.length) return 0.0;
  const { times } = dayOffsets(flows);
  if (rate <= -1.0) return NaN;
  const log1p = Math.log1p(rate);
  let total = 0.0;
  for (let i = 0; i < flows.length; i += 1) {
    const exponent = -times[i] * log1p;
    const factor = exponent > 700 ? Infinity : Math.exp(exponent);
    total += flows[i][1] * factor;
  }
  return total;
}

/** Solve for the annualised money-weighted return. Never throws on bad data. */
export function xirr(
  flowsInput: readonly CashFlow[],
  options: { tol?: number; max_iter?: number } = {},
): XirrResult {
  const tol = options.tol ?? 1e-8;
  const maxIter = options.max_iter ?? 200;
  const flows = [...flowsInput].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  if (!flows.length) return emptyResult("No cash flows supplied.");

  const { times, span } = dayOffsets(flows);
  const notes: string[] = [];
  if (0 < span && span < 30) {
    notes.push(
      "Very short investment period; XIRR is arithmetically valid but " +
      "sensitive to a few days of timing.",
    );
  }

  if (flows.length < 2) {
    return emptyResult("Fewer than two cash flows.", span, notes);
  }
  if (!flows.some(([, cf]) => cf > 0) || !flows.some(([, cf]) => cf < 0)) {
    return emptyResult(
      "Cash flows do not change sign (need money in and money out).", span, notes,
    );
  }
  if (span === 0) {
    const net = flows.reduce((sum, [, cf]) => sum + cf, 0.0);
    if (Math.abs(net) < 1e-12) {
      return { rate: 0.0, npv_at_rate: 0.0, iterations: 0, span_days: 0, reason: null, notes: [...notes] };
    }
    return emptyResult(
      "All cash flows fall on the same day; no time value to solve.", span, notes,
    );
  }

  const values = GRID.map((r) => npv(r, flows));
  let bracket: [number, number] | null = null;
  for (let i = 0; i < GRID.length - 1; i += 1) {
    const a = values[i];
    const b = values[i + 1];
    if (!Number.isFinite(a) || !Number.isFinite(b)) continue;
    if (a === 0.0) {
      return { rate: GRID[i], npv_at_rate: 0.0, iterations: 0, span_days: span, reason: null, notes: [...notes] };
    }
    if ((a > 0 && b < 0) || (a < 0 && b > 0)) {
      bracket = [GRID[i], GRID[i + 1]];
      break;
    }
  }
  if (bracket === null) {
    return emptyResult(
      "No rate between -99.99% and 1e8% zeroes the net present value.", span, notes,
    );
  }

  let [lo, hi] = bracket;
  let fLo = npv(lo, flows);
  for (let it = 1; it <= maxIter; it += 1) {
    const mid = 0.5 * (lo + hi);
    const fMid = npv(mid, flows);
    if (Math.abs(fMid) < 1e-10 || hi - lo < tol) {
      return { rate: mid, npv_at_rate: fMid, iterations: it, span_days: span, reason: null, notes: [...notes] };
    }
    if ((fMid > 0) === (fLo > 0)) {
      lo = mid;
      fLo = fMid;
    } else {
      hi = mid;
    }
  }
  const mid = 0.5 * (lo + hi);
  return {
    rate: mid,
    npv_at_rate: npv(mid, flows),
    iterations: maxIter,
    span_days: span,
    reason: null,
    notes: [...notes, "Bisection hit the iteration limit."],
  };
}

/**
 * Independent Newton-Raphson solver, used only to cross-check `xirr`.
 * Deliberately a different algorithm: analytic derivative, no bracketing grid.
 */
export function xirrNewton(
  flowsInput: readonly CashFlow[],
  options: { guess?: number; max_iter?: number } = {},
): XirrResult {
  const guess = options.guess ?? 0.1;
  const maxIter = options.max_iter ?? 100;
  const flows = [...flowsInput].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  if (!flows.length) return emptyResult("Newton: flows are degenerate.");
  const { times, span } = dayOffsets(flows);
  if (
    flows.length < 2 ||
    !flows.some(([, cf]) => cf > 0) ||
    !flows.some(([, cf]) => cf < 0)
  ) {
    return emptyResult("Newton: flows are degenerate.", span);
  }
  let r = guess;
  for (let it = 1; it <= maxIter; it += 1) {
    const f = npv(r, flows);
    let deriv = 0.0;
    const log1p = Math.log1p(r);
    for (let i = 0; i < flows.length; i += 1) {
      const exponent = -times[i] * log1p;
      const factor = exponent < 700 ? Math.exp(exponent) : Infinity;
      deriv += flows[i][1] * factor * (-times[i] / (1.0 + r));
    }
    if (Math.abs(f) < 1e-10) {
      return { rate: r, npv_at_rate: f, iterations: it, span_days: span, reason: null, notes: [] };
    }
    if (deriv === 0 || !Number.isFinite(deriv)) {
      return emptyResult("Newton: zero/non-finite derivative.", span);
    }
    const next = r - f / deriv;
    if (next <= -1 || !Number.isFinite(next)) {
      return emptyResult("Newton: stepped outside r > -1.", span);
    }
    if (Math.abs(next - r) < 1e-10) {
      return { rate: next, npv_at_rate: npv(next, flows), iterations: it, span_days: span, reason: null, notes: [] };
    }
    r = next;
  }
  return emptyResult("Newton: no convergence.", span);
}

/** Append the 'what you still hold today' positive cash flow. */
export function withTerminalValue(
  flows: readonly CashFlow[],
  valuationDate: ISODate,
  terminalValue: number,
): CashFlow[] {
  const out: CashFlow[] = [...flows];
  if (terminalValue !== 0.0) out.push([valuationDate, terminalValue]);
  return out;
}
