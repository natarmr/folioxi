// Browser-safe port of the *reducer* half of `engine/ingest.py`.
//
//   import { casDataToPortfolio } from "@/lib/ingest";
//
// The PDF is parsed in v2's browser layer; this module only reduces the parsed
// object. Nothing here reads a file, opens a PDF, or retains investor PII.

export * from "./types";
export * from "./core";
export * from "./cas";
export * from "./cdsl";
export * from "./manual";
