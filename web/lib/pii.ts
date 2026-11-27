// Keep in sync with the engine's find_pii() and the old web/app.js guard.
// The mobile regex deliberately matches [6-9]\d{9} exactly so long numeric
// analytics are not mistaken for phone numbers.
const PATTERNS: Array<[string, RegExp]> = [
  ["email", /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/],
  ["pan", /\b[A-Z]{5}\d{4}[A-Z]\b/],
  ["mobile", /(?<!\d)[6-9]\d{9}(?!\d)/],
];

export function piiHits(text: string): string[] {
  return PATTERNS.filter(([, re]) => re.test(text)).map(([name]) => name);
}

// Refuse to render a Result that carries PII-like patterns anywhere in its
// JSON. Called before React state is set, so a hit never reaches the DOM.
export function safeResult(text: string): unknown {
  const hits = piiHits(text);
  if (hits.length) throw new Error(`Refusing to render: PII-like patterns ${hits.join(", ")}.`);
  const parsed: unknown = JSON.parse(text);
  if (
    !parsed ||
    typeof parsed !== "object" ||
    (parsed as { stats?: unknown }).stats === undefined ||
    (parsed as { overall?: unknown }).overall === undefined
  ) {
    throw new Error("That JSON is not an engine Result.");
  }
  return parsed;
}
