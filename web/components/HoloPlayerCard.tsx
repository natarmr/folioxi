"use client";

import { useEffect, useRef, useState } from "react";
import { toPng } from "html-to-image";
import HoloCard from "./HoloCard";
import PlayerCard, { type PreviewOverrides } from "./PlayerCard";
import type { Result } from "@/lib/types";

// In-memory only: the image is derived from an already PII-scanned Result and
// is never written to storage. Caching it means the report view reuses the
// capture made on the intake page instead of showing a plain-card fallback.
const imageCache = new Map<string, string>();

// Render the real card into an image, then hand it to HoloCard so the foil is
// driven by the actual scores. The capture node is parked in a 0×0 clipped
// holder (not display:none) so fonts and the CSS-art avatar decode before the
// WebGL texture is uploaded. A failed capture falls back to the plain card.
export default function HoloPlayerCard({
  result,
  preview,
  width = 300,
  className = "",
  style,
}: {
  result: Result;
  preview?: PreviewOverrides;
  width?: number;
  className?: string;
  style?: React.CSSProperties;
}) {
  const sourceRef = useRef<HTMLDivElement>(null);
  const [image, setImage] = useState<string | null>(null);
  const key = JSON.stringify({ result, preview });

  useEffect(() => {
    let alive = true;
    const cached = imageCache.get(key);
    if (cached) {
      setImage(cached);
      return () => { alive = false; };
    }
    setImage(null);
    const node = sourceRef.current;
    if (!node) return;
    (async () => {
      await document.fonts.ready;
      const url = await toPng(node, { pixelRatio: 2, cacheBust: true });
      imageCache.set(key, url);
      if (alive) setImage(url);
    })().catch(() => {});
    return () => { alive = false; };
  }, [key]);

  return (
    <>
      <div aria-hidden="true" className="card-capture-source" style={{ position: "fixed", left: 0, top: 0, width: 0, height: 0, overflow: "hidden", zIndex: -1, pointerEvents: "none" }}>
        <div ref={sourceRef} style={{ width: 540 }}>
          <PlayerCard result={result} preview={preview} />
        </div>
      </div>

      {image ? (
        <HoloCard
          image={image}
          alt={`${result.archetype} portfolio card`}
          preset="gold"
          foilColor="#e9cc74"
          intensity={0.55}
          scale={1.1}
          edgeSparkle={0.9}
          frame={3.5}
          glare={0.4}
          tiltMax={12}
          hoverScale={1.04}
          width={width}
          radius={14}
          className={className}
          style={style}
        />
      ) : (
        // Sized placeholder, not the plain card: a capture takes a moment and
        // showing the unstyled fallback is the flash people notice on open.
        <div
          aria-hidden="true"
          className={`card-holder card-capture-pending ${className}`}
          style={{ ...style, aspectRatio: "540 / 820", borderRadius: 14 }}
        />
      )}
    </>
  );
}
