// Shared privacy policy for both Next.js response headers and the <meta> CSP
// fallback used by the pure static export on GitHub Pages (where custom
// response headers are not applied).

export function privacyCsp(): string {
  const exportOrigin = new URL(
    process.env.NEXT_PUBLIC_EXPORT_API_BASE ?? "http://127.0.0.1:8000",
  ).origin;
  return [
    "default-src 'self'",
    `connect-src 'self' ${exportOrigin}`,
    "img-src 'self' data: blob:",
    "style-src 'self' 'unsafe-inline'",
    "font-src 'self' data:",
    "worker-src 'self' blob:",
    "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'none'",
  ].join("; ");
}
