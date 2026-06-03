// Typed client for the QueryMind /api/admin/* endpoints.

const BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }
  return (await res.json()) as T;
}

// ---------- Schema ---------------------------------------------------------
export type SchemaColumn = {
  table: string;
  column: string;
  type: string;
  not_null: boolean;
  pk: boolean;
  description: string;
  sensitive: boolean;
};
export const getSchema = () => call<{ columns: SchemaColumn[] }>("/api/admin/schema");
export const patchSchema = (body: {
  table: string; column: string; description?: string; sensitive?: boolean;
}) => call("/api/admin/schema", { method: "PATCH", body: JSON.stringify(body) });

// ---------- Examples -------------------------------------------------------
export type Example = { id: number; question: string; sql: string; query_type: string };
export const getExamples = () => call<{ examples: Example[] }>("/api/admin/examples");
export const addExample = (body: { question: string; sql: string; query_type: string }) =>
  call("/api/admin/examples", { method: "POST", body: JSON.stringify(body) });
export const deleteExample = (id: number) =>
  call(`/api/admin/examples/${id}`, { method: "DELETE" });

// ---------- Logs -----------------------------------------------------------
export type LogRow = {
  id: number; question: string; sql: string | null;
  query_type: string | null; row_count: number; latency_ms: number;
  status: string; error: string | null; created_at: string;
};
export type LogStats = { total: number; by_status: Record<string, number>; avg_latency_ms: number };
export const getLogs = (params: { limit?: number; status?: string; q?: string } = {}) => {
  const qs = new URLSearchParams();
  if (params.limit) qs.set("limit", String(params.limit));
  if (params.status) qs.set("status", params.status);
  if (params.q) qs.set("q", params.q);
  return call<{ logs: LogRow[]; stats: LogStats }>(`/api/admin/logs?${qs}`);
};

// ---------- Guardrails -----------------------------------------------------
export type Guardrails = { block_destructive: boolean; max_row_limit: number; auto_limit: boolean };
export const getGuardrails = () => call<Guardrails>("/api/admin/guardrails");
export const setGuardrails = (body: Partial<Guardrails>) =>
  call<Guardrails>("/api/admin/guardrails", { method: "POST", body: JSON.stringify(body) });

// ---------- Model ----------------------------------------------------------
export type ModelConfig = {
  provider: string; model: string; temperature: number; max_tokens: number; dialect: string;
};
export const getModelConfig = () => call<ModelConfig>("/api/admin/config");
export const setModelConfig = (body: Partial<ModelConfig>) =>
  call<ModelConfig>("/api/admin/config", { method: "POST", body: JSON.stringify(body) });
