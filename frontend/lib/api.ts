// Typed client for the QueryMind FastAPI backend.

export type QueryResponse = {
  question: string;
  sql: string | null;
  rows: Record<string, unknown>[];
  columns: string[];
  row_count: number;
  nl_summary: string | null;
  latency_ms: number;
  query_type: string | null;
  error: string | null;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

export async function runQuery(question: string): Promise<QueryResponse> {
  const res = await fetch(`${API_BASE}/api/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }
  return (await res.json()) as QueryResponse;
}
