"use client";

import { useState } from "react";
import { runQuery, QueryResponse } from "@/lib/api";
import { ResultCard } from "@/components/ResultCard";

type Message =
  | { role: "user"; text: string }
  | { role: "assistant"; result: QueryResponse };

const SAMPLE_QUESTIONS = [
  "Top 5 best-selling products",
  "Total revenue per country",
  "Average rating per category",
  "Orders in the last 30 days",
  "How many customers from India?",
];

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  async function send(question: string) {
    const q = question.trim();
    if (!q || loading) return;
    setLoading(true);
    setMessages((m) => [...m, { role: "user", text: q }]);
    setInput("");
    try {
      const result = await runQuery(q);
      setMessages((m) => [...m, { role: "assistant", result }]);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          result: {
            question: q,
            sql: null,
            rows: [],
            columns: [],
            row_count: 0,
            nl_summary: null,
            latency_ms: 0,
            query_type: null,
            error: `Network/API error: ${msg}`,
          },
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col px-4 py-6">
      {/* Header */}
      <header className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            QueryMind <span className="text-slate-400">/ ask your database</span>
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Type a question in plain English. We&apos;ll translate it to safe SQL and run it.
          </p>
        </div>
        <a
          href="/admin"
          className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          Admin
        </a>
      </header>

      {/* Sample question chips */}
      {messages.length === 0 && (
        <div className="mb-6">
          <div className="mb-2 text-xs uppercase tracking-wide text-slate-500">Try one of these</div>
          <div className="flex flex-wrap gap-2">
            {SAMPLE_QUESTIONS.map((q) => (
              <button
                key={q}
                onClick={() => send(q)}
                disabled={loading}
                className="rounded-full border border-slate-200 px-3 py-1.5 text-xs text-slate-600 hover:border-slate-300 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Chat history */}
      <div className="flex-1 space-y-4">
        {messages.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="flex justify-end">
              <div className="max-w-[80%] rounded-2xl rounded-br-sm bg-blue-600 px-4 py-2 text-sm text-white shadow-sm">
                {m.text}
              </div>
            </div>
          ) : (
            <div key={i} className="flex justify-start">
              <div className="w-full max-w-[95%]">
                <ResultCard result={m.result} />
              </div>
            </div>
          )
        )}
        {loading && (
          <div className="flex items-center gap-2 text-sm text-slate-500">
            <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-slate-400" />
            Thinking…
          </div>
        )}
      </div>

      {/* Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
        className="sticky bottom-0 mt-6 flex items-end gap-2 bg-[var(--background)] py-3"
      >
        <textarea
          rows={2}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(input);
            }
          }}
          placeholder="Ask a question — e.g. 'top 5 categories by revenue'"
          className="flex-1 resize-none rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-100 dark:border-slate-700 dark:bg-slate-900"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="rounded-xl bg-blue-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
        >
          {loading ? "..." : "Ask"}
        </button>
      </form>
    </main>
  );
}
