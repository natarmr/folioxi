// Shared privacy policy for both Next.js response headers and the <meta> CSP
// fallback used by the pure static export on Cloudflare Pages. There is no
// backend and no external origin: the site is 100% same-origin static files.

export function privacyCsp(): string {
  return [
    "default-src 'self'",
    "connect-src 'self'",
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
