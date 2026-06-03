"""Build the schema text the LLM sees.

`SCHEMA_TEXT` is a property-style function so it always reflects the
current sensitive-columns config (set by the Admin UI in Phase 8).
"""

import sqlite3
from pathlib import Path

from app.config import sensitive_columns

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent.parent
REPO_ROOT = BACKEND.parent
DB_PATH = REPO_ROOT / "data" / "querymind.db"
DICTIONARY_PATH = BACKEND / "db" / "data_dictionary.md"


def _read_schema_from_db() -> list[tuple[str, list[tuple[str, str]]]]:
    """Return [(table_name, [(col_name, col_type), ...]), ...]."""
    con = sqlite3.connect(DB_PATH)
    tables = [
        r[0] for r in con.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name"
        )
    ]
    schema: list[tuple[str, list[tuple[str, str]]]] = []
    for t in tables:
        cols = [(c[1], c[2]) for c in con.execute(f"PRAGMA table_info({t})")]
        schema.append((t, cols))
    con.close()
    return schema


def build_schema_text() -> str:
    sensitive = sensitive_columns()    # {"customers.email", ...}
    lines: list[str] = []
    for table, cols in _read_schema_from_db():
        visible = [
            f"{name} {ctype}"
            for name, ctype in cols
            if f"{table}.{name}" not in sensitive
        ]
        lines.append(f"{table}({', '.join(visible)})")
    return "\n".join(lines)


def load_dictionary() -> str:
    if not DICTIONARY_PATH.exists():
        return ""
    return DICTIONARY_PATH.read_text(encoding="utf-8")


# All tables (insensitive to column-level redactions — validator still
# needs to know which tables exist).
ALLOWED_TABLES = {t for t, _ in _read_schema_from_db()}


def __getattr__(name: str):
    """Lazy module attributes — recompute SCHEMA_TEXT on each read so
    Admin UI changes take effect without a server restart."""
    if name == "SCHEMA_TEXT":
        return build_schema_text()
    if name == "DICTIONARY_TEXT":
        return load_dictionary()
    raise AttributeError(name)
