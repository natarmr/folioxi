# 28 Nov 2026 — Removing the card-open flash

Clicking the card briefly showed a plain, unanimated card before the foil
version appeared. Cause: `HoloPlayerCard` renders a plain `PlayerCard` fallback
while `html-to-image.toPng` captures the source node, and the report view mounts
a fresh instance that re-ran the capture even though the intake page had just
done it.

Two changes:
- an in-memory `Map` keyed by the `Result` holds the captured data URL, so the
  second instance starts with the image already available;
- while a first capture is still in flight, the component renders a sized
  shimmer placeholder instead of the plain card.

Verified in Brave with the synthetic sample: before the click, immediately
after it, and after the walkout there is exactly one `.holo-card`, zero plain
`.fut-card` nodes outside the hidden capture source, and zero pending
placeholders. `npm run build` and `npm run check:privacy` remain green.
