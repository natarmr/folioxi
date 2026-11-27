import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "How it works & glossary — FolioXI",
  description: "Every term we use and every formula behind the six card stats. Plain language, no advice.",
};

export default function MethodologyLayout({ children }: { children: React.ReactNode }) {
  return children;
}
