"use client";

import { QueryResponse } from "@/lib/api";

export function ResultCard({ result }: { result: QueryResponse }) {
  if (result.error) {
    return (
      <div className="rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-800 dark:border-red-700 dark:bg-red-950 dark:text-red-200">
        <div className="mb-1 font-semibold">Error</div>
        <div>{result.error}</div>
        {result.sql && (
          <pre className="mt-2 overflow-x-auto rounded bg-red-100 p-2 text-xs dark:bg-red-900">
            {result.sql}
          </pre>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-700 dark:bg-slate-900">
      {/* NL summary */}
      {result.nl_summary && (
        <p className="text-base text-slate-800 dark:text-slate-100">{result.nl_summary}</p>
      )}

      {/* Meta row */}
      <div className="flex flex-wrap gap-2 text-xs text-slate-500 dark:text-slate-400">
        {result.query_type && (
          <span className="rounded-full bg-slate-100 px-2 py-0.5 dark:bg-slate-800">
            {result.query_type}
          </span>
        )}
        <span className="rounded-full bg-slate-100 px-2 py-0.5 dark:bg-slate-800">
          {result.row_count} row{result.row_count === 1 ? "" : "s"}
        </span>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 dark:bg-slate-800">
          {result.latency_ms} ms
        </span>
      </div>

      {/* SQL */}
      {result.sql && (
        <details className="text-xs">
          <summary className="cursor-pointer select-none text-slate-500 hover:text-slate-700 dark:text-slate-400">
            Show SQL
          </summary>
          <pre className="mt-2 overflow-x-auto rounded bg-slate-100 p-3 text-slate-800 dark:bg-slate-800 dark:text-slate-100">
            {result.sql}
          </pre>
        </details>
      )}

      {/* Result table */}
      {result.rows.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                {result.columns.map((c) => (
                  <th
                    key={c}
                    className="border-b border-slate-200 px-3 py-2 text-left font-medium text-slate-700 dark:border-slate-700 dark:text-slate-200"
                  >
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.rows.slice(0, 100).map((row, i) => (
                <tr key={i} className="even:bg-slate-50/50 dark:even:bg-slate-800/40">
                  {result.columns.map((c) => (
                    <td
                      key={c}
                      className="border-b border-slate-100 px-3 py-2 text-slate-700 dark:border-slate-800 dark:text-slate-300"
                    >
                      {formatCell(row[c])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {result.rows.length > 100 && (
            <div className="bg-slate-50 px-3 py-1 text-xs text-slate-500 dark:bg-slate-800 dark:text-slate-400">
              Showing first 100 of {result.rows.length} rows.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function formatCell(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") return v.toLocaleString();
  return String(v);
}
