import type { Result } from "./types";

// The export service renders an already PII-scanned Result into a downloadable
// PNG or PDF. It never receives a CAS file, password or investor detail.
const BASE = (process.env.NEXT_PUBLIC_EXPORT_API_BASE ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export type ExportKind = "card" | "report";

export async function downloadExport(result: Result, kind: ExportKind): Promise<void> {
  const response = await fetch(`${BASE}/export/${kind}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(result),
  });

  if (!response.ok) {
    let detail = "";
    try {
      detail = ((await response.json()) as { detail?: string }).detail ?? "";
    } catch {
      // non-JSON error body — fall back to the status code
    }
    throw new Error(detail || `Export failed (${response.status}).`);
  }

  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") ?? "";
  const filename = /filename="?([^";]+)"?/.exec(disposition)?.[1]
    ?? `foliox-${kind}-${result.as_of}.${kind === "card" ? "png" : "pdf"}`;

  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
