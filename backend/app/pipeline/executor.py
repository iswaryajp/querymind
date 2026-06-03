"""Execute validated SQL against the SQLite DB in READ-ONLY mode."""

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
DB_PATH = REPO_ROOT / "data" / "querymind.db"

# Read-only URI: even if a SQL injection slipped through validation,
# the connection itself refuses writes.
_RO_URI = f"file:{DB_PATH.as_posix()}?mode=ro"


@dataclass
class ExecResult:
    rows: list[dict]
    columns: list[str]
    row_count: int
    latency_ms: int
    error: str | None = None


def execute_sql(sql: str, timeout_seconds: float = 5.0) -> ExecResult:
    """Run a SELECT and return rows as list[dict]."""
    started = time.perf_counter()
    try:
        con = sqlite3.connect(_RO_URI, uri=True, timeout=timeout_seconds)
        con.row_factory = sqlite3.Row
        cur = con.execute(sql)
        rows = [dict(r) for r in cur.fetchall()]
        columns = [d[0] for d in cur.description] if cur.description else []
        con.close()
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return ExecResult(rows=rows, columns=columns, row_count=len(rows),
                          latency_ms=elapsed_ms)
    except sqlite3.Error as e:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return ExecResult(rows=[], columns=[], row_count=0,
                          latency_ms=elapsed_ms, error=str(e))
