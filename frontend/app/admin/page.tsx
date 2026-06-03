"use client";

import { useEffect, useState } from "react";
import {
  SchemaColumn, getSchema, patchSchema,
  Example, getExamples, addExample, deleteExample,
  LogRow, LogStats, getLogs,
  Guardrails, getGuardrails, setGuardrails,
  ModelConfig, getModelConfig, setModelConfig,
} from "@/lib/admin-api";

const TABS = ["Schema", "Examples", "Logs", "Guardrails", "Model"] as const;
type Tab = (typeof TABS)[number];

export default function AdminPage() {
  const [tab, setTab] = useState<Tab>("Schema");
  return (
    <main className="mx-auto max-w-6xl px-4 py-6">
      <header className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight">QueryMind Admin</h1>
        <a href="/" className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800">
          ← Back to Chat
        </a>
      </header>

      <nav className="mb-6 flex flex-wrap gap-1 border-b border-slate-200 dark:border-slate-700">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm transition-colors ${
              tab === t
                ? "border-b-2 border-blue-600 text-blue-600"
                : "text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
            }`}
          >
            {t}
          </button>
        ))}
      </nav>

      {tab === "Schema" && <SchemaPanel />}
      {tab === "Examples" && <ExamplesPanel />}
      {tab === "Logs" && <LogsPanel />}
      {tab === "Guardrails" && <GuardrailsPanel />}
      {tab === "Model" && <ModelPanel />}
    </main>
  );
}

// ----------------------------------------------------------------------------
function SchemaPanel() {
  const [cols, setCols] = useState<SchemaColumn[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingKey, setSavingKey] = useState<string | null>(null);

  useEffect(() => { reload(); }, []);
  async function reload() {
    setLoading(true);
    try { const r = await getSchema(); setCols(r.columns); }
    finally { setLoading(false); }
  }

  async function toggleSensitive(c: SchemaColumn) {
    const key = `${c.table}.${c.column}`;
    setSavingKey(key);
    try {
      await patchSchema({ table: c.table, column: c.column, sensitive: !c.sensitive });
      setCols((cs) => cs.map((x) => x.table === c.table && x.column === c.column ? { ...x, sensitive: !c.sensitive } : x));
    } finally { setSavingKey(null); }
  }

  async function saveDescription(c: SchemaColumn, description: string) {
    await patchSchema({ table: c.table, column: c.column, description });
    setCols((cs) => cs.map((x) => x.table === c.table && x.column === c.column ? { ...x, description } : x));
  }

  if (loading) return <div className="text-sm text-slate-500">Loading…</div>;

  const byTable = cols.reduce<Record<string, SchemaColumn[]>>((acc, c) => {
    (acc[c.table] = acc[c.table] || []).push(c);
    return acc;
  }, {});

  return (
    <div className="space-y-6">
      <p className="text-sm text-slate-600 dark:text-slate-400">
        Browse columns. Toggle <b>Sensitive</b> to hide a column from the LLM&apos;s prompt entirely.
        Edit the description to help the model understand what a column means.
      </p>
      {Object.entries(byTable).map(([table, rows]) => (
        <section key={table}>
          <h2 className="mb-2 font-semibold">{table}</h2>
          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800">
                <tr>
                  <th className="px-3 py-2 text-left">Column</th>
                  <th className="px-3 py-2 text-left">Type</th>
                  <th className="px-3 py-2 text-left">Description</th>
                  <th className="px-3 py-2 text-center">Sensitive</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((c) => {
                  const k = `${c.table}.${c.column}`;
                  return (
                    <tr key={k} className="border-b border-slate-100 last:border-b-0 dark:border-slate-800">
                      <td className="px-3 py-2 font-mono text-xs">{c.column}{c.pk && <span className="ml-1 text-amber-600">PK</span>}</td>
                      <td className="px-3 py-2 text-xs text-slate-500">{c.type}</td>
                      <td className="px-3 py-2">
                        <input
                          defaultValue={c.description}
                          onBlur={(e) => e.target.value !== c.description && saveDescription(c, e.target.value)}
                          placeholder="(no description)"
                          className="w-full rounded border border-slate-200 bg-transparent px-2 py-1 text-xs focus:border-blue-400 focus:outline-none dark:border-slate-700"
                        />
                      </td>
                      <td className="px-3 py-2 text-center">
                        <button
                          onClick={() => toggleSensitive(c)}
                          disabled={savingKey === k}
                          className={`rounded-full px-3 py-0.5 text-xs ${c.sensitive ? "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300" : "bg-slate-100 text-slate-500 dark:bg-slate-800"}`}
                        >
                          {c.sensitive ? "SENSITIVE" : "visible"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </div>
  );
}

// ----------------------------------------------------------------------------
function ExamplesPanel() {
  const [items, setItems] = useState<Example[]>([]);
  const [loading, setLoading] = useState(true);
  const [adding, setAdding] = useState(false);
  const [q, setQ] = useState(""); const [sql, setSql] = useState(""); const [qt, setQt] = useState("SELECT_SIMPLE");

  useEffect(() => { reload(); }, []);
  async function reload() {
    setLoading(true);
    try { const r = await getExamples(); setItems(r.examples); } finally { setLoading(false); }
  }
  async function add() {
    if (!q.trim() || !sql.trim()) return;
    setAdding(true);
    try { await addExample({ question: q.trim(), sql: sql.trim(), query_type: qt }); setQ(""); setSql(""); await reload(); }
    finally { setAdding(false); }
  }
  async function remove(id: number) {
    if (!confirm("Delete this example?")) return;
    await deleteExample(id); await reload();
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 p-4 dark:border-slate-700">
        <h2 className="mb-3 font-semibold">Add a new example</h2>
        <div className="space-y-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Question (English)" className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900" />
          <textarea value={sql} onChange={(e) => setSql(e.target.value)} placeholder="SQL" rows={3} className="w-full rounded border border-slate-300 px-2 py-1.5 font-mono text-xs dark:border-slate-700 dark:bg-slate-900" />
          <div className="flex items-center gap-2">
            <select value={qt} onChange={(e) => setQt(e.target.value)} className="rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option>SELECT_SIMPLE</option>
              <option>SELECT_AGGREGATE</option>
              <option>SELECT_JOIN</option>
              <option>SELECT_TEMPORAL</option>
            </select>
            <button onClick={add} disabled={adding} className="rounded bg-blue-600 px-3 py-1.5 text-sm text-white hover:bg-blue-700 disabled:opacity-50">{adding ? "Adding…" : "Add"}</button>
          </div>
        </div>
      </section>

      {loading ? <div className="text-sm text-slate-500">Loading…</div> : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                <th className="px-3 py-2 text-left">ID</th>
                <th className="px-3 py-2 text-left">Type</th>
                <th className="px-3 py-2 text-left">Question</th>
                <th className="px-3 py-2 text-left">SQL</th>
                <th className="px-3 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {items.map((ex) => (
                <tr key={ex.id} className="border-b border-slate-100 last:border-b-0 dark:border-slate-800">
                  <td className="px-3 py-2 text-xs text-slate-500">{ex.id}</td>
                  <td className="px-3 py-2 text-xs"><span className="rounded bg-slate-100 px-2 py-0.5 dark:bg-slate-800">{ex.query_type}</span></td>
                  <td className="px-3 py-2">{ex.question}</td>
                  <td className="px-3 py-2 font-mono text-xs text-slate-600 dark:text-slate-400">{ex.sql.slice(0, 100)}{ex.sql.length > 100 ? "…" : ""}</td>
                  <td className="px-3 py-2"><button onClick={() => remove(ex.id)} className="text-xs text-red-600 hover:underline">delete</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ----------------------------------------------------------------------------
function LogsPanel() {
  const [logs, setLogs] = useState<LogRow[]>([]);
  const [stats, setStats] = useState<LogStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => { reload(); /* eslint-disable-next-line */ }, [statusFilter]);
  async function reload() {
    setLoading(true);
    try { const r = await getLogs({ limit: 100, status: statusFilter || undefined, q: search || undefined }); setLogs(r.logs); setStats(r.stats); }
    finally { setLoading(false); }
  }

  return (
    <div className="space-y-4">
      {stats && (
        <div className="flex flex-wrap gap-3 text-sm">
          <Stat label="Total" value={stats.total} />
          <Stat label="OK" value={stats.by_status.ok || 0} />
          <Stat label="Refused" value={stats.by_status.refused || 0} />
          <Stat label="Blocked" value={stats.by_status.blocked || 0} />
          <Stat label="Errors" value={stats.by_status.error || 0} />
          <Stat label="Avg latency (ok)" value={`${stats.avg_latency_ms} ms`} />
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <input value={search} onChange={(e) => setSearch(e.target.value)} onKeyDown={(e) => e.key === "Enter" && reload()} placeholder="Search question…" className="flex-1 min-w-[200px] rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900" />
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900">
          <option value="">all statuses</option>
          <option>ok</option><option>refused</option><option>blocked</option><option>error</option>
        </select>
        <button onClick={reload} className="rounded border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700">Refresh</button>
      </div>

      {loading ? <div className="text-sm text-slate-500">Loading…</div> : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                <th className="px-3 py-2 text-left">When</th>
                <th className="px-3 py-2 text-left">Status</th>
                <th className="px-3 py-2 text-left">Question</th>
                <th className="px-3 py-2 text-right">Rows</th>
                <th className="px-3 py-2 text-right">Latency</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id} className="border-b border-slate-100 last:border-b-0 dark:border-slate-800">
                  <td className="px-3 py-2 text-xs text-slate-500 whitespace-nowrap">{l.created_at}</td>
                  <td className="px-3 py-2 text-xs"><StatusBadge status={l.status} /></td>
                  <td className="px-3 py-2">{l.question}</td>
                  <td className="px-3 py-2 text-right text-xs">{l.row_count}</td>
                  <td className="px-3 py-2 text-right text-xs text-slate-500">{l.latency_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-lg border border-slate-200 px-3 py-2 dark:border-slate-700">
      <div className="text-xs text-slate-500">{label}</div>
      <div className="text-base font-semibold">{value}</div>
    </div>
  );
}
function StatusBadge({ status }: { status: string }) {
  const color = status === "ok" ? "bg-green-100 text-green-800 dark:bg-green-950 dark:text-green-300" :
                status === "refused" ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300" :
                status === "blocked" ? "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300" :
                "bg-slate-100 text-slate-700 dark:bg-slate-800";
  return <span className={`rounded-full px-2 py-0.5 ${color}`}>{status}</span>;
}

// ----------------------------------------------------------------------------
function GuardrailsPanel() {
  const [cfg, setCfg] = useState<Guardrails | null>(null);
  useEffect(() => { getGuardrails().then(setCfg); }, []);
  async function update(patch: Partial<Guardrails>) {
    const r = await setGuardrails(patch); setCfg(r);
  }
  if (!cfg) return <div className="text-sm text-slate-500">Loading…</div>;
  return (
    <div className="max-w-xl space-y-4">
      <Toggle label="Block destructive intent (recommended)" value={cfg.block_destructive} onChange={(v) => update({ block_destructive: v })} />
      <Toggle label="Auto-append LIMIT to queries without one" value={cfg.auto_limit} onChange={(v) => update({ auto_limit: v })} />
      <div>
        <label className="text-sm">Max row limit</label>
        <input type="number" min={10} max={100000} value={cfg.max_row_limit}
          onChange={(e) => setCfg({ ...cfg, max_row_limit: Number(e.target.value) })}
          onBlur={(e) => update({ max_row_limit: Number(e.target.value) })}
          className="mt-1 block w-32 rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900" />
      </div>
    </div>
  );
}
function Toggle({ label, value, onChange }: { label: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex items-center gap-3 text-sm">
      <button type="button" onClick={() => onChange(!value)}
        className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${value ? "bg-blue-600" : "bg-slate-300 dark:bg-slate-700"}`}>
        <span className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${value ? "translate-x-6" : "translate-x-1"}`} />
      </button>
      {label}
    </label>
  );
}

// ----------------------------------------------------------------------------
function ModelPanel() {
  const [cfg, setCfg] = useState<ModelConfig | null>(null);
  useEffect(() => { getModelConfig().then(setCfg); }, []);
  async function update(patch: Partial<ModelConfig>) {
    const r = await setModelConfig(patch); setCfg(r);
  }
  if (!cfg) return <div className="text-sm text-slate-500">Loading…</div>;
  return (
    <div className="max-w-xl space-y-4">
      <Field label="Provider">
        <select value={cfg.provider} onChange={(e) => update({ provider: e.target.value })} className="rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900">
          <option value="groq">Groq</option>
        </select>
      </Field>
      <Field label="Model">
        <select value={cfg.model} onChange={(e) => update({ model: e.target.value })} className="rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900">
          <option value="llama-3.3-70b-versatile">llama-3.3-70b-versatile</option>
          <option value="llama-3.1-8b-instant">llama-3.1-8b-instant</option>
          <option value="mixtral-8x7b-32768">mixtral-8x7b-32768</option>
          <option value="gemma2-9b-it">gemma2-9b-it</option>
        </select>
      </Field>
      <Field label="Temperature">
        <input type="number" min={0} max={2} step={0.1} value={cfg.temperature}
          onChange={(e) => setCfg({ ...cfg, temperature: Number(e.target.value) })}
          onBlur={(e) => update({ temperature: Number(e.target.value) })}
          className="w-24 rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900" />
      </Field>
      <Field label="Max tokens">
        <input type="number" min={64} max={4096} step={64} value={cfg.max_tokens}
          onChange={(e) => setCfg({ ...cfg, max_tokens: Number(e.target.value) })}
          onBlur={(e) => update({ max_tokens: Number(e.target.value) })}
          className="w-24 rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900" />
      </Field>
      <Field label="SQL dialect">
        <select value={cfg.dialect} onChange={(e) => update({ dialect: e.target.value })} className="rounded border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900">
          <option value="sqlite">SQLite</option>
          <option value="postgres">PostgreSQL</option>
          <option value="mysql">MySQL</option>
        </select>
      </Field>
    </div>
  );
}
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="block text-sm">{label}</label>
      <div className="mt-1">{children}</div>
    </div>
  );
}
