import type { NextConfig } from "next";
import { privacyCsp } from "./lib/csp";

const privacyHeaders = [
  {
    key: "Content-Security-Policy",
    value: privacyCsp(),
  },
  { key: "Referrer-Policy", value: "no-referrer" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
];

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The scheduled GitHub Actions job builds a pure static site for Pages.
  // Local development keeps the normal Next.js server and its response headers.
  ...(process.env.STATIC_EXPORT === "1"
    ? { output: "export" as const, images: { unoptimized: true } }
    : {}),
  async headers() {
    return [{ source: "/:path*", headers: privacyHeaders }];
  },
};

export default nextConfig;
