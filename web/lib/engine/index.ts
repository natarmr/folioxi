// Browser-safe port of `src/fundface/engine`. Import from here:
//   import { analyze, createContractReference } from "@/lib/engine";
// Every export is a pure function or a plain type; there are no loaders,
// no file IO, no DOM/Node APIs and no mutable module state.

export * from "./dates";
export * from "./pycompat";
export * from "./models";
export * from "./reference";
export * from "./adapter";
export * from "./xirr";
export * from "./overlap";
export * from "./fees";
export * from "./concentration";
export * from "./discipline";
export * from "./volatility";
export * from "./benchmark";
export * from "./merge";
export * from "./result";
export * from "./scoring";
export * from "./analyze";
