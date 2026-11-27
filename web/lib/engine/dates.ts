// Mirrors the `datetime.date` arithmetic used by the Python engine.
// Dates are ISO-8601 calendar-day strings ("YYYY-MM-DD"), which sort
// chronologically as plain strings and never involve a local timezone.
// Pure functions only: no clock reads, no DOM, no Node APIs.

export type ISODate = string;

function parts(value: ISODate): [number, number, number] {
  const head = value.length > 10 ? value.slice(0, 10) : value;
  const bit = head.split("-");
  return [Number(bit[0]), Number(bit[1]), Number(bit[2])];
}

function pad2(value: number): string {
  return value < 10 ? `0${value}` : String(value);
}

function fromUTC(millis: number): ISODate {
  const d = new Date(millis);
  return `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}`;
}

/** `(b - a).days` in Python: an exact whole-day difference. */
export function daysBetween(a: ISODate, b: ISODate): number {
  const [ay, am, ad] = parts(a);
  const [by, bm, bd] = parts(b);
  return Math.round((Date.UTC(by, bm - 1, bd) - Date.UTC(ay, am - 1, ad)) / 86_400_000);
}

/** `a + timedelta(days=delta)` in Python. */
export function addDays(a: ISODate, delta: number): ISODate {
  const [y, m, d] = parts(a);
  return fromUTC(Date.UTC(y, m - 1, d + delta));
}

/** Python's `d.year * 12 + d.month`, used by SIP continuity. */
export function monthIndex(d: ISODate): number {
  const [y, m] = parts(d);
  return y * 12 + m;
}

/** ISO strings compare in calendar order, so a plain comparison is enough. */
export function compareDates(a: ISODate, b: ISODate): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

export function minDate(values: Iterable<ISODate>): ISODate | null {
  let best: ISODate | null = null;
  for (const value of values) if (best === null || value < best) best = value;
  return best;
}

export function maxDate(values: Iterable<ISODate>): ISODate | null {
  let best: ISODate | null = null;
  for (const value of values) if (best === null || value > best) best = value;
  return best;
}
