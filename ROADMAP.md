# QueryMind — Step-by-Step Build Roadmap

A learning-first guide to build the Text-to-SQL capstone end to end. Each phase has a goal, the concepts you'll learn, the steps, and a "done when" checkpoint. **Type the code yourself** — the snippets here are reference, not copy-paste.

---

## Phase 0 — Setup (1–2 hours)

**Goal:** Get your machine ready. No AI code yet.

**What you'll learn:** Python virtual environments, project structure, API keys.

### Steps
1. Install Python 3.11+ (`python --version` should print 3.11 or higher).
2. Install Node.js 20+ (for the frontend later).
3. Create the project folders:
   ```
   capstone/
   ├── backend/
   ├── frontend/   (we'll create this in Phase 7)
   ├── data/       (for the SQLite DB)
   └── eval/       (for the test queries)
   ```
4. In `backend/`, create a virtual environment:
   ```powershell
   cd backend
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
5. Create `backend/requirements.txt` with these packages (we'll install in Phase 2):
   ```
   fastapi
   uvicorn[standard]
   anthropic                # or openai if you prefer
   sqlglot
   chromadb
   python-dotenv
   pydantic
   ```
6. Get an LLM API key:
   - **Anthropic Claude** (recommended): https://console.anthropic.com — add a few dollars of credit.
   - Or **OpenAI**: https://platform.openai.com.
7. Create `backend/.env` (and add it to `.gitignore` immediately):
   ```
   ANTHROPIC_API_KEY=sk-ant-...
   ```

**Done when:** `python --version` works, your venv is activated, your `.env` file exists with a key.

**Pitfall:** Never commit `.env`. Create `.gitignore` with `.venv/`, `.env`, `__pycache__/`, `*.db`, `node_modules/`, `.next/` before your first `git add`.

---

## Phase 1 — Database & Schema (2–3 hours)

**Goal:** Build the SQLite database your AI will query. Pick a domain you find interesting.

**What you'll learn:** Schema design, foreign keys, seed data, why "schema linking" is hard.

### Pick a domain
The brief requires **≥ 6 tables, ≥ 3 aggregate patterns, ≥ 2 date/time fields, and 1 schema ambiguity**. I suggest a simple e-commerce schema — it's intuitive and hits all requirements:

```
customers(id, name, email, country, created_at)
categories(id, name, parent_id)
products(id, name, category_id, price, stock, created_at)
orders(id, customer_id, order_date, status, total_amount)
order_items(id, order_id, product_id, quantity, unit_price)
reviews(id, product_id, customer_id, rating, comment, review_date)
```

**Ambiguity case:** Both `orders.total_amount` and `SUM(order_items.quantity * order_items.unit_price)` could mean "order total." The Schema Linker (Phase 5) will need to handle this.

### Steps
1. In `backend/`, create `db/schema.sql` with `CREATE TABLE` statements (with foreign keys).
2. Create `db/seed.py` — a small Python script that uses the built-in `sqlite3` library to:
   - Drop and recreate tables (so it's repeatable).
   - Insert **at least 1,000 rows** per primary table. Use the `Faker` library (`pip install faker`) to generate realistic names, emails, dates.
   - Make sure your seed data has variety: orders across multiple years, products in multiple categories, customers in multiple countries — so date-range and aggregate queries are meaningful.
3. Create a "data dictionary" — `db/data_dictionary.md` — listing each column and its human-readable meaning. This becomes input to the Schema Linker later.

### Reference snippet
```python
# db/seed.py (sketch — fill in the rest yourself)
import sqlite3, random
from faker import Faker
from datetime import datetime, timedelta

DB_PATH = "data/querymind.db"
fake = Faker()

def main():
    con = sqlite3.connect(DB_PATH)
    with open("db/schema.sql") as f:
        con.executescript(f.read())
    # ... insert customers, categories, products, orders, items, reviews ...
    con.commit()
    con.close()

if __name__ == "__main__":
    main()
```

**Done when:** Running `python db/seed.py` produces `data/querymind.db`, and you can open it (use [DB Browser for SQLite](https://sqlitebrowser.org/)) and see ≥ 1,000 rows in each main table.

**Concept callout — Foreign keys in SQLite:** SQLite doesn't enforce foreign keys by default. Run `PRAGMA foreign_keys = ON;` at the start of your seed script.

---

## Phase 2 — FastAPI Backend Skeleton (1–2 hours)

**Goal:** A running web server with one `/query` endpoint that echoes back hardcoded data. No LLM yet.

**What you'll learn:** FastAPI basics, Pydantic models, async endpoints, CORS.

### Steps
1. `pip install -r requirements.txt` inside your activated venv.
2. Create the folder structure:
   ```
   backend/
   ├── app/
   │   ├── __init__.py
   │   ├── main.py          # FastAPI app + CORS
   │   ├── api/
   │   │   ├── __init__.py
   │   │   └── query.py     # /query endpoint
   │   ├── models/
   │   │   └── schemas.py   # Pydantic request/response models
   │   └── pipeline/        # we'll fill this in Phase 3-6
   │       └── __init__.py
   └── requirements.txt
   ```
3. Define Pydantic models in `schemas.py`: `QueryRequest`, `QueryResponse` (with fields for `sql`, `rows`, `columns`, `nl_summary`, `latency_ms`, `errors`).
4. In `main.py`, instantiate FastAPI, add CORS middleware (allow `http://localhost:3000`), include the router.
5. In `api/query.py`, make `POST /api/query` return a hardcoded fake result for now — just to prove the wiring works.
6. Run it: `uvicorn app.main:app --reload`. Open `http://localhost:8000/docs` — FastAPI auto-generates Swagger UI.
7. Test with the Swagger UI "Try it out" button.

**Done when:** You can hit `POST /api/query` with `{"question": "anything"}` and get back hardcoded JSON.

**Concept callout:** FastAPI's auto-generated `/docs` is your best friend for testing while you build. Use it instead of curl or Postman.

---

## Phase 3 — SQL Generator (the LLM call) (2–3 hours)

**Goal:** Make a *real* end-to-end NL → SQL → result work, with **no validation or retrieval yet** — just the raw LLM call.

**What you'll learn:** Prompt engineering, system vs. user messages, why "schema in the prompt" matters.

### Steps
1. Create `backend/app/pipeline/sql_generator.py`.
2. Write a function `generate_sql(question: str, schema_text: str) -> dict` that:
   - Builds a prompt with: (a) instructions to write SQLite SELECT only, (b) the schema, (c) the user question.
   - Calls the Anthropic API.
   - Parses the response to extract just the SQL.
3. Load the schema once at server startup — read `db/schema.sql` into a string and pass it as `schema_text`.
4. Create `backend/app/pipeline/executor.py` with `execute_sql(sql: str) -> dict` that opens a **read-only** SQLite connection (`sqlite3.connect("file:...?mode=ro", uri=True)`), runs the query, returns rows + columns.
5. Wire `query.py` to call: `generate_sql` → `execute_sql` → return.

### Reference prompt skeleton
```
You are a SQL expert. Given the schema below, write a single SQLite
SELECT query that answers the user's question. Return ONLY the SQL,
no markdown, no explanation.

Schema:
{schema_text}

Question: {question}

SQL:
```

### Reference Anthropic call
```python
from anthropic import Anthropic
client = Anthropic()  # picks up ANTHROPIC_API_KEY from env

resp = client.messages.create(
    model="claude-sonnet-4-5",
    max_tokens=1024,
    messages=[{"role": "user", "content": prompt}],
)
sql = resp.content[0].text.strip()
```

**Done when:** You can POST `{"question": "How many customers are there?"}` and get back the actual count from your database.

**Pitfall — markdown fences:** LLMs love to wrap SQL in ```sql ... ``` blocks. Strip them: `sql = sql.replace("```sql", "").replace("```", "").strip()`.

**Pitfall — wrong dialect:** Tell the model the dialect (SQLite) explicitly in the prompt, or it'll generate PostgreSQL-only syntax like `DATE_TRUNC`.

---

## Phase 4 — SQL Validator & Guardrails (2 hours)

**Goal:** Block destructive SQL **before** it ever runs. This is the single most important safety component.

**What you'll learn:** SQL parsing with `sqlglot`, defense-in-depth, why "blocklist of keywords" alone is not enough.

### Steps
1. Create `backend/app/pipeline/validator.py` with `validate_sql(sql: str) -> ValidationResult`.
2. **Layer 1 — parse:** Use `sqlglot.parse_one(sql, dialect="sqlite")`. If it fails, reject.
3. **Layer 2 — statement type:** Reject anything that isn't a `Select`. `sqlglot` exposes this via the parsed AST node type.
4. **Layer 3 — forbidden keywords:** Even inside a SELECT, scan for `DROP`, `DELETE`, `UPDATE`, `INSERT`, `TRUNCATE`, `ALTER`, `ATTACH`, `PRAGMA`. (A malicious model could write `SELECT * FROM (DELETE ...)` in some dialects.)
5. **Layer 4 — schema check:** Walk the AST, collect referenced table/column names, verify they exist in your schema. If unknown table — reject.
6. **Layer 5 — auto LIMIT:** If no `LIMIT` clause, append `LIMIT 1000` (or whatever your Guardrails Config says).
7. Wire it: `generate_sql` → `validate_sql` → `execute_sql`. On validation fail, return the error to the user; **don't execute**.

### Reference sketch
```python
import sqlglot
from sqlglot import expressions as exp

FORBIDDEN = {"DROP","DELETE","UPDATE","INSERT","TRUNCATE","ALTER","PRAGMA","ATTACH","DETACH","CREATE","REPLACE"}

def validate_sql(sql: str, allowed_tables: set[str]) -> dict:
    try:
        tree = sqlglot.parse_one(sql, dialect="sqlite")
    except Exception as e:
        return {"valid": False, "error": f"parse error: {e}"}

    if not isinstance(tree, exp.Select):
        return {"valid": False, "error": "only SELECT allowed"}

    upper = sql.upper()
    for kw in FORBIDDEN:
        if kw in upper:
            return {"valid": False, "error": f"forbidden keyword: {kw}"}

    # ... schema check, auto-LIMIT ...
    return {"valid": True, "sanitized_sql": str(tree)}
```

**Done when:** Trying `{"question": "Drop the customers table"}` returns a refusal, not an error trace, and your DB is intact.

---

## Phase 5 — Schema Linker & Examples Retriever (3–4 hours)

**Goal:** Make the LLM **more accurate** by giving it richer context — column descriptions and similar past examples.

**What you'll learn:** RAG fundamentals, embeddings, vector search, few-shot prompting.

### Part A — Schema Linker
1. Create `backend/app/pipeline/schema_linker.py`.
2. Maintain a JSON file `db/schema_meta.json` that maps each column to a human-readable description:
   ```json
   {
     "orders.total_amount": "The final billed amount for an order, including tax.",
     "products.price": "The unit price of a product in USD.",
     ...
   }
   ```
3. Function `link_schema(question: str) -> str` that returns an "enriched schema block" with descriptions. For now, return the whole schema with all descriptions. (You can get fancier later — only return relevant tables.)

### Part B — Examples Retriever (mini RAG)
1. Hand-write **30 example pairs** in `backend/data/examples.json`:
   ```json
   [
     {"question": "Total revenue last month", "sql": "SELECT SUM(total_amount) FROM orders WHERE order_date >= date('now','start of month','-1 month') AND order_date < date('now','start of month')"},
     {"question": "Top 5 products by sales", "sql": "SELECT p.name, SUM(oi.quantity) AS sold FROM order_items oi JOIN products p ON p.id=oi.product_id GROUP BY p.id ORDER BY sold DESC LIMIT 5"}
   ]
   ```
2. Create `backend/app/pipeline/examples.py`:
   - On startup, embed every example's `question` using Anthropic's API (or use `sentence-transformers` for offline embedding).
   - Store embeddings in ChromaDB (`PersistentClient(path="data/chroma")`).
   - `retrieve_examples(question: str, k: int = 5)` returns the top-k most similar (question, sql) pairs.
3. Inject those examples into the SQL generator prompt as few-shot context:
   ```
   Here are some example questions and their SQL:
   Q: {ex1.question}
   A: {ex1.sql}
   ...
   Now answer this question:
   Q: {user_question}
   A:
   ```

**Done when:** Asking "What's our top product by revenue last quarter?" produces noticeably better SQL than in Phase 3 (with proper date arithmetic and joins).

**Concept callout — Why few-shot helps:** Models learn the *style* and *conventions* of your schema from examples. Without examples, you'll get generic SQL that hallucinates column names.

---

## Phase 6 — Query Classifier & Result Formatter (1–2 hours)

**Goal:** Wrap the pipeline with the two pieces that bookend it.

**What you'll learn:** Lightweight LLM-based classification, structured output.

### Classifier
1. Create `pipeline/classifier.py`. One LLM call (small model is fine) that returns one of: `SELECT_SIMPLE`, `SELECT_AGGREGATE`, `SELECT_JOIN`, `SELECT_TEMPORAL`, `UNSUPPORTED`.
2. If `UNSUPPORTED`, short-circuit and return a friendly error — don't even hit the SQL generator.
3. Log the classification — it's useful telemetry.

### Result Formatter
1. Create `pipeline/formatter.py`.
2. Take the raw rows + columns from the executor.
3. Build a one-line NL summary by asking the LLM: *"In one sentence, summarize what these query results show. Columns: {cols}. First row: {row}."*
4. Return `{"table": rows, "nl_summary": "..."}`.

**Done when:** Your `/query` endpoint returns a full payload: classification, sql, rows, columns, nl_summary, latency_ms.

---

## Phase 7 — Next.js Frontend (Chat UI) (3–4 hours)

**Goal:** A chat interface where users type questions and see results in a sortable table.

**What you'll learn:** Next.js App Router, client components, fetch + state, shadcn/ui.

### Steps
1. `cd capstone && npx create-next-app@latest frontend` (choose: TypeScript yes, Tailwind yes, App Router yes).
2. Install shadcn/ui: `cd frontend && npx shadcn@latest init`, then `npx shadcn@latest add button input card table tabs`.
3. Create `frontend/app/page.tsx` — the chat page:
   - Input box (controlled component).
   - Submit button.
   - Message list (user messages on right, assistant on left).
   - For each assistant message, render: NL summary, then the SQL in a `<code>` block, then a `<Table>` of the rows.
4. Create `frontend/lib/api.ts` with a typed `runQuery(question: string)` that POSTs to `http://localhost:8000/api/query`.
5. Add a loading state (disable button + show spinner while waiting).
6. Add an error state (red banner if `/query` returns an error).

**Done when:** You can type "How many orders last week?" in the browser and see results.

**Pitfall — CORS:** If you see `CORS error` in the browser console, double-check your FastAPI CORS middleware allows `http://localhost:3000`.

---

## Phase 8 — Admin UI (5 Panels) (5–6 hours)

**Goal:** The admin dashboard with the 5 required panels.

**What you'll learn:** Tabs UI, CRUD over a REST API, file-backed state.

This is the largest UI phase. Tackle one panel at a time. Each panel needs a corresponding backend endpoint.

### Backend endpoints to build (`backend/app/api/admin.py`)
| Endpoint | Purpose |
|---|---|
| `GET /api/admin/schema` | Return all tables + columns + descriptions from `schema_meta.json` |
| `PATCH /api/admin/schema/{col}` | Update one column's description; mark as sensitive |
| `GET /api/admin/examples` | List few-shot examples |
| `POST /api/admin/examples` | Add a new example (and re-embed) |
| `DELETE /api/admin/examples/{id}` | Remove an example |
| `GET /api/admin/logs` | Return query log (read from a SQLite `query_logs` table) |
| `GET /api/admin/guardrails` | Return current guardrails config (read from JSON) |
| `POST /api/admin/guardrails` | Update guardrails config |
| `GET /api/admin/config` | Return model config |
| `POST /api/admin/config` | Update model config |

**Important:** Add a `query_logs` table to your SQLite DB (separate from your domain tables) and log every query — NL input, generated SQL, status, latency, row count, timestamp. Both the user-facing pipeline and the admin Logs panel read/write this.

### Frontend (`frontend/app/admin/page.tsx`)
- Use shadcn `Tabs` for the 5 panels.
- Schema Manager: a table of columns with an edit button per row.
- Examples Manager: list with delete buttons + a form to add new examples.
- Query Logs: a paginated table; add a search/filter input.
- Guardrails Config: toggle switches for "block DROP", "block DELETE", a number input for max LIMIT.
- Model Config: dropdown for provider/model/temperature.

**Done when:** All 5 panels render and CRUD operations persist (refresh the page and your changes are still there).

---

## Phase 9 — Evaluation Harness (2–3 hours)

**Goal:** Quantify how good your system is, per the rubric.

**What you'll learn:** Eval design, Execution Accuracy vs. Exact Match, `sqlglot.diff`.

### Steps
1. Create `eval/test_queries.json` — 25 test cases:
   ```json
   [
     {
       "question": "How many customers are from India?",
       "expected_sql": "SELECT COUNT(*) FROM customers WHERE country = 'India'",
       "query_type": "SELECT_SIMPLE"
     },
     ...
   ]
   ```
2. Cover all query types: simple, aggregate, join, temporal.
3. Create `eval/run_eval.py`:
   - For each test case: call your `/query` endpoint → get the generated SQL.
   - Run **both** the generated SQL and the expected SQL against the DB.
   - **Execution Accuracy:** compare result sets row-by-row (sort first if order doesn't matter).
   - **Exact Match:** normalize both SQL strings (`sqlglot.transpile`) and compare; or use `sqlglot.diff` for semantic comparison.
4. Output a CSV: `test_id, question, expected_sql, generated_sql, exec_match, exact_match, latency_ms`.
5. Generate a per-query-type breakdown.

**Done when:** Running `python eval/run_eval.py` outputs a CSV and a summary table. Aim for **≥ 50% Execution Accuracy** to pass.

**Concept callout — Why execution accuracy matters more than exact match:** Two different SQL queries can return the same result. "Top 5 by SUM(price)" and "Top 5 by SUM(price) ASC LIMIT 5 DESC" might match. Always weight execution accuracy higher.

---

## Phase 10 — Polish, README & Demo (2 hours)

**Goal:** A submission-ready repo.

### Steps
1. Write `README.md` with:
   - **Domain choice** and why you picked e-commerce.
   - **Architecture diagram** (you can use the one from the assignment brief, or draw your own with [excalidraw.com](https://excalidraw.com)).
   - **Setup steps**: clone, `pip install`, `python db/seed.py`, `uvicorn`, `npm install`, `npm run dev`.
   - **Environment variables** (`ANTHROPIC_API_KEY`).
   - **Sample queries** users can try.
   - **Known limitations** (be honest — examples: doesn't handle nested subqueries well, struggles with date arithmetic across timezones, etc.).
   - **Evaluation results** — paste your eval CSV summary.
2. Record a 3–5 minute demo video: load the chat UI, ask 3 questions, show the admin panels, show a guardrail blocking `DROP TABLE`.
3. Push to a public GitHub repo. Verify `.env` is **not** in the commit.

---

## Things to skip (for now)

To stay in scope, **don't** attempt these on first pass — come back if you have time:
- Multi-dialect support (`sqlglot.transpile`)
- Self-healing SQL retry
- Chart auto-generation
- Semantic caching
- Voice input
- Authentication

---

## Estimated total time: 22–32 hours

Realistic for a beginner: **5–7 calendar days** at 4–5 hours/day. Phase 8 (admin UI) is the biggest single chunk; budget a full day for it.

---

## How to use this roadmap

- Tackle phases **in order**. Each phase depends on the previous.
- After each phase, **commit to git** with a message like `phase 3: sql generator working`. This is your safety net.
- When you get stuck on a phase, **come back and ask me**. Bring: the phase you're on, what you tried, the exact error message. I'll help you unstuck without writing the code for you.
- Don't over-engineer. The rubric only requires the components listed in the brief. Skip the bonus items until everything basic works.
