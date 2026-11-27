import type { NextConfig } from "next";

// The only cross-origin call the site makes is the user-triggered export of an
// already PII-scanned Result to the stateless card/report render service.
const exportOrigin = new URL(
  process.env.NEXT_PUBLIC_EXPORT_API_BASE ?? "http://127.0.0.1:8000",
).origin;

const privacyHeaders = [
  {
    key: "Content-Security-Policy",
    // Static assets are same-origin; the export origin is added for the two
    // download POSTs only. No storage, cookies or telemetry is used.
    value: `default-src 'self'; connect-src 'self' ${exportOrigin}; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; worker-src 'self' blob:; script-src 'self' 'unsafe-inline' 'unsafe-eval'; object-src 'none'; base-uri 'self'; form-action 'none'`,
  },
  { key: "Referrer-Policy", value: "no-referrer" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
];

const nextConfig: NextConfig = {
  reactStrictMode: true,
  async headers() {
    return [{ source: "/:path*", headers: privacyHeaders }];
  },
};

export default nextConfig;
