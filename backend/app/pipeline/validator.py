"""SQL validator — the safety layer between LLM-generated SQL and execution.

Five defensive layers:
  1. Parse with sqlglot (rejects unparseable garbage)
  2. Statement type must be SELECT (no INSERT/UPDATE/DROP/etc.)
  3. Forbidden keyword scan (belt-and-suspenders against tricks)
  4. Schema check — every referenced table must exist in our DB
  5. Auto-append LIMIT if missing
"""

import re
from dataclasses import dataclass
from typing import Optional

import sqlglot
from sqlglot import expressions as exp

from app.pipeline.schema_loader import ALLOWED_TABLES

# Forbidden keywords — scanned as whole words against the raw SQL text.
FORBIDDEN = {
    "DROP", "DELETE", "UPDATE", "INSERT", "TRUNCATE", "ALTER",
    "ATTACH", "DETACH", "PRAGMA", "CREATE", "REPLACE",
    "GRANT", "REVOKE", "VACUUM", "REINDEX",
}

DEFAULT_LIMIT = 1000


@dataclass
class ValidationResult:
    valid: bool
    sanitized_sql: str
    error: Optional[str] = None


def validate_sql(sql: str, max_limit: int = DEFAULT_LIMIT) -> ValidationResult:
    """Run all 5 safety layers. Returns a structured result."""
    sql = (sql or "").strip()
    if not sql:
        return ValidationResult(False, "", "empty query")

    # ------------------------------------------------------------------ Layer 1
    # Parse the SQL into a sqlglot AST. If parsing fails the query isn't
    # even valid SQL — reject immediately.
    try:
        tree = sqlglot.parse_one(sql, dialect="sqlite")
    except Exception as e:
        return ValidationResult(False, "", f"parse error: {e}")

    if tree is None:
        return ValidationResult(False, "", "could not parse query")

    # ------------------------------------------------------------------ Layer 2
    # The top-level statement must be a SELECT. Anything else (Insert,
    # Update, Delete, Create, Drop, ...) is its own sqlglot expression
    # class and would not match exp.Select.
    if not isinstance(tree, exp.Select):
        return ValidationResult(
            False, "", "only SELECT statements are allowed"
        )

    # ------------------------------------------------------------------ Layer 3
    # Belt-and-suspenders text scan. Use word boundaries so column names
    # like "inserted_at" don't false-trigger on INSERT.
    upper = sql.upper()
    for kw in FORBIDDEN:
        if re.search(rf"\b{kw}\b", upper):
            return ValidationResult(False, "", f"forbidden keyword: {kw}")

    # Reject multi-statement payloads (sqlglot.parse_one returns the first;
    # this catches "; DROP TABLE x" style injections).
    if ";" in sql.rstrip(";"):
        return ValidationResult(False, "", "multiple statements not allowed")

    # ------------------------------------------------------------------ Layer 4
    # Every table the query references must be in our known schema.
    allowed_lower = {t.lower() for t in ALLOWED_TABLES}
    referenced = {
        t.name.lower() for t in tree.find_all(exp.Table) if t.name
    }
    unknown = referenced - allowed_lower
    if unknown:
        return ValidationResult(
            False, "", f"unknown tables: {sorted(unknown)}"
        )

    # ------------------------------------------------------------------ Layer 5
    # Auto-append LIMIT if the query doesn't have one (or clamp if it
    # asked for too much).
    existing_limit = tree.args.get("limit")
    if existing_limit is None:
        tree.limit(max_limit, copy=False)
    else:
        try:
            asked = int(existing_limit.expression.this)
            if asked > max_limit:
                tree.limit(max_limit, copy=False)
        except (AttributeError, ValueError, TypeError):
            # Non-literal LIMIT (e.g. parameter); leave alone.
            pass

    sanitized = tree.sql(dialect="sqlite")
    return ValidationResult(True, sanitized, None)
