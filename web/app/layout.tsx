import type { Metadata } from "next";
import "./globals.css";

import { privacyCsp } from "@/lib/csp";

export const metadata: Metadata = {
  title: "FolioXI — every portfolio gets a rating",
  description: "A FIFA-style player card for mutual-fund portfolios, scored from CAS statements.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        {/* GitHub Pages serves the static export without custom response
            headers, so the same policy is repeated as a meta fallback. */}
        <meta httpEquiv="Content-Security-Policy" content={privacyCsp()} />
      </head>
      <body>{children}</body>
    </html>
  );
}
