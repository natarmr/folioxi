// Expands the compact same-origin reference bundle into the plain row arrays
// expected by createContractReference. The on-disk format is columnar to keep
// the static download small; nothing here stores or caches user data.

export interface CompactTable {
  columns: string[];
  rows: unknown[][];
}

export interface CompactBundle {
  month: string;
  contract_version?: string;
  benchmark?: { scheme_id: string; amfi_code: string; name?: string };
  source_month?: string;
  row_counts?: Record<string, number>;
  datasets: Record<string, CompactTable>;
}

export interface ExpandedBundle {
  month: string;
  benchmark?: CompactBundle["benchmark"];
  datasets: Record<string, Record<string, unknown>[]>;
}

export function expandBundle(compact: CompactBundle): ExpandedBundle {
  const datasets: Record<string, Record<string, unknown>[]> = {};
  for (const [name, table] of Object.entries(compact.datasets)) {
    datasets[name] = table.rows.map((row) => {
      const out: Record<string, unknown> = {};
      table.columns.forEach((column, index) => { out[column] = row[index]; });
      return out;
    });
  }
  return { month: compact.month, benchmark: compact.benchmark, datasets };
}
