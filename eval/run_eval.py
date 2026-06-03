"""QueryMind evaluation harness.

For each test in test_queries.json:
  1. Run the full pipeline (intent guard -> generator -> validator -> executor)
     on the natural-language question to get the GENERATED SQL.
  2. Execute the GENERATED SQL and the EXPECTED SQL against the live DB.
  3. Compute:
       - exec_match:  do the two result sets equal each other?
       - exact_match: are the two SQL strings semantically identical
                      (sqlglot transpile + compare)?
  4. Write per-test rows to CSV and print an overall summary.

Run:
    cd backend && python ../eval/run_eval.py
    cd backend && .venv\\Scripts\\python.exe ..\\eval\\run_eval.py
"""

import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import sqlglot

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
BACKEND = REPO_ROOT / "backend"
sys.path.insert(0, str(BACKEND))

# Import after sys.path so `app...` is on PYTHONPATH.
from app.pipeline.executor import execute_sql      # noqa: E402
from app.pipeline.intent_guard import check_destructive_intent  # noqa: E402
from app.pipeline.sql_generator import generate_sql  # noqa: E402
from app.pipeline.validator import validate_sql    # noqa: E402

TEST_PATH = HERE / "test_queries.json"
OUT_PATH = HERE / "eval_results.csv"


# ----------------------------------------------------------------------------
def _normalize_value(v):
    if v is None:
        return None
    if isinstance(v, float):
        return round(v, 2)
    return v


def _normalize_rows(rows: list[dict]) -> list[tuple]:
    """Return a sorted list of tuples so order doesn't break comparison."""
    if not rows:
        return []
    keys = sorted(rows[0].keys())
    norm = [tuple(_normalize_value(r.get(k)) for k in keys) for r in rows]
    norm.sort(key=lambda t: tuple(str(x) for x in t))
    return norm


def result_sets_equal(rows_a: list[dict], rows_b: list[dict]) -> bool:
    a = _normalize_rows(rows_a)
    b = _normalize_rows(rows_b)
    return a == b


def sql_semantically_equal(a: str, b: str) -> bool:
    try:
        na = sqlglot.transpile(a, read="sqlite", write="sqlite")[0]
        nb = sqlglot.transpile(b, read="sqlite", write="sqlite")[0]
        return na.strip() == nb.strip()
    except Exception:
        return False


# ----------------------------------------------------------------------------
def run_one(test: dict) -> dict:
    started = time.perf_counter()
    qid = test["id"]
    q = test["question"]
    expected_sql = test["expected_sql"]
    qtype = test["query_type"]

    row: dict = {
        "id": qid,
        "query_type": qtype,
        "question": q,
        "expected_sql": expected_sql,
        "generated_sql": "",
        "exec_match": False,
        "exact_match": False,
        "row_count_expected": 0,
        "row_count_generated": 0,
        "latency_ms": 0,
        "error": None,
    }

    # 1. Intent guard — should never refuse a benign question
    refusal = check_destructive_intent(q)
    if refusal:
        row["error"] = f"unexpected_refusal: {refusal}"
        row["latency_ms"] = int((time.perf_counter() - started) * 1000)
        return row

    # 2. Generate SQL
    try:
        gen = generate_sql(q)
    except Exception as e:
        row["error"] = f"generation_error: {e}"
        row["latency_ms"] = int((time.perf_counter() - started) * 1000)
        return row
    row["generated_sql"] = gen.sql

    # 3. Validate
    v = validate_sql(gen.sql)
    if not v.valid:
        row["error"] = f"validator_blocked: {v.error}"
        row["latency_ms"] = int((time.perf_counter() - started) * 1000)
        return row
    sanitized = v.sanitized_sql

    # 4. Execute both
    exp = execute_sql(expected_sql)
    got = execute_sql(sanitized)
    row["row_count_expected"] = exp.row_count
    row["row_count_generated"] = got.row_count

    if got.error:
        row["error"] = f"generated_sql_error: {got.error}"
    if exp.error:
        row["error"] = (row["error"] or "") + f" | expected_sql_error: {exp.error}"

    # 5. Metrics
    row["exec_match"] = (
        not got.error and not exp.error
        and result_sets_equal(exp.rows, got.rows)
    )
    row["exact_match"] = sql_semantically_equal(expected_sql, sanitized)
    row["latency_ms"] = int((time.perf_counter() - started) * 1000)
    return row


# ----------------------------------------------------------------------------
def main():
    tests = json.loads(TEST_PATH.read_text(encoding="utf-8"))
    print(f"Running {len(tests)} test cases...\n")

    results: list[dict] = []
    for t in tests:
        r = run_one(t)
        status = "PASS" if r["exec_match"] else ("ERR " if r["error"] else "FAIL")
        print(
            f"  [{status}] #{r['id']:2}  ({r['query_type']:17})  "
            f"exec={'Y' if r['exec_match'] else 'N'}  "
            f"exact={'Y' if r['exact_match'] else 'N'}  "
            f"{r['question'][:60]}"
        )
        if r["error"]:
            print(f"           error: {r['error'][:120]}")
        results.append(r)

    # ---- Summary -----------------------------------------------------------
    n = len(results)
    n_exec = sum(1 for r in results if r["exec_match"])
    n_exact = sum(1 for r in results if r["exact_match"])

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"  Total tests                  : {n}")
    print(f"  Execution Accuracy           : {n_exec}/{n}  ({n_exec/n*100:.1f}%)")
    print(f"  Exact Match Rate (semantic)  : {n_exact}/{n}  ({n_exact/n*100:.1f}%)")
    print()
    print("  Per-query-type Execution Accuracy:")
    per_type: dict[str, list[bool]] = defaultdict(list)
    for r in results:
        per_type[r["query_type"]].append(r["exec_match"])
    for qt, vals in sorted(per_type.items()):
        passed = sum(vals)
        print(f"    {qt:18}  {passed}/{len(vals)}  ({passed/len(vals)*100:.1f}%)")

    avg_latency = sum(r["latency_ms"] for r in results) / max(1, n)
    print(f"\n  Average latency per test     : {avg_latency:.0f} ms")
    print(f"\n  Rubric pass threshold        : Execution Accuracy >= 50%")
    print(f"  Status                       : {'PASS' if n_exec/n >= 0.5 else 'FAIL'}")

    # ---- CSV ---------------------------------------------------------------
    cols = list(results[0].keys()) if results else []
    with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(results)
    print(f"\n  CSV written to: {OUT_PATH}")


if __name__ == "__main__":
    main()
