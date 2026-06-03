"""Lightweight query log — a separate SQLite file so we don't pollute
the read-only main DB.
"""

import sqlite3
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
REPO_ROOT = BACKEND.parent
LOG_DB_PATH = REPO_ROOT / "data" / "logs.db"


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(LOG_DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_logs_db() -> None:
    con = _connect()
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS query_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            question    TEXT    NOT NULL,
            sql         TEXT,
            query_type  TEXT,
            row_count   INTEGER NOT NULL DEFAULT 0,
            latency_ms  INTEGER NOT NULL DEFAULT 0,
            status      TEXT    NOT NULL,
            error       TEXT,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_logs_created ON query_logs(created_at)")
    con.commit()
    con.close()


def log_query(
    question: str,
    sql: Optional[str],
    query_type: Optional[str],
    row_count: int,
    latency_ms: int,
    status: str,
    error: Optional[str],
) -> int:
    init_logs_db()
    con = _connect()
    cur = con.execute(
        """INSERT INTO query_logs
           (question, sql, query_type, row_count, latency_ms, status, error)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (question, sql, query_type, row_count, latency_ms, status, error),
    )
    log_id = cur.lastrowid
    con.commit()
    con.close()
    return log_id


def list_logs(limit: int = 100, offset: int = 0,
              status: Optional[str] = None,
              q: Optional[str] = None) -> list[dict]:
    init_logs_db()
    con = _connect()
    sql = "SELECT * FROM query_logs WHERE 1=1"
    params: list = []
    if status:
        sql += " AND status = ?"
        params.append(status)
    if q:
        sql += " AND question LIKE ?"
        params.append(f"%{q}%")
    sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
    params += [limit, offset]
    rows = [dict(r) for r in con.execute(sql, params)]
    con.close()
    return rows


def log_stats() -> dict:
    init_logs_db()
    con = _connect()
    total = con.execute("SELECT COUNT(*) FROM query_logs").fetchone()[0]
    by_status = {
        r[0]: r[1] for r in con.execute(
            "SELECT status, COUNT(*) FROM query_logs GROUP BY status"
        )
    }
    avg_latency = con.execute(
        "SELECT ROUND(AVG(latency_ms), 0) FROM query_logs WHERE status='ok'"
    ).fetchone()[0] or 0
    con.close()
    return {"total": total, "by_status": by_status, "avg_latency_ms": avg_latency}
