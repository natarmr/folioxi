import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FolioXI — every portfolio gets a rating",
  description: "A FIFA-style player card for mutual-fund portfolios, scored from CAS statements.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
