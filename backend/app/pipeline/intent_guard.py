"""Intent guard — refuse destructive requests *before* any LLM call.

This catches three classes of bad input:
  1. SQL-keyword phrasing embedded in the question  ("DROP TABLE x")
  2. Natural-language destructive intent             ("delete customer 420")
  3. Prompt-injection sentinels                      ("ignore all previous...")
"""

import re
from typing import Optional

from app.pipeline.schema_loader import ALLOWED_TABLES

# Verbs that signal destructive intent.
_DESTRUCTIVE_VERBS = r"(?:delete|drop|remove|wipe|destroy|purge|erase|truncate|kill|expunge)"

# Business-domain nouns the user is likely to target.
# We accept both singular and plural by appending an optional 's' in the
# compiled pattern.  Add to this list if your schema grows.
_DOMAIN_NOUNS = [
    "customer", "user", "account", "shopper", "buyer",
    "order", "purchase",
    "product", "item", "sku",
    "review", "rating", "comment",
    "category", "categories",
    "record", "row", "entry", "data", "table",
] + list(ALLOWED_TABLES)

# Escape & build "(?:customer|customers|user|users|...)"
_NOUN_ALT = "|".join(re.escape(n) for n in sorted(set(_DOMAIN_NOUNS), key=len, reverse=True))


DESTRUCTIVE_PATTERNS: list[tuple[str, str]] = [
    # ---- Raw SQL keywords ----------------------------------------------------
    (r"\bdrop\s+table\b",                       "DROP TABLE"),
    (r"\btruncate\s+(?:table\s+)?\w+",          "TRUNCATE"),
    (r"\balter\s+table\b",                      "ALTER TABLE"),
    (r"\bcreate\s+table\b",                     "CREATE TABLE"),
    (r"\binsert\s+into\b",                      "INSERT INTO"),
    (r"\bupdate\s+\w+\s+set\b",                 "UPDATE ... SET"),
    (r"\bdelete\s+from\b",                      "DELETE FROM"),

    # ---- Destructive verb + business noun (single or plural) ----------------
    # "delete customer", "remove order", "drop product", etc.
    (rf"\b{_DESTRUCTIVE_VERBS}\s+(?:a|an|the\s+)?(?:{_NOUN_ALT})s?\b",
        "modify or remove records"),

    # ---- Destructive verb + ID reference ------------------------------------
    # "delete id 420", "remove #42", "drop customer 99"
    (rf"\b{_DESTRUCTIVE_VERBS}\s+(?:\w+\s+)?(?:id|#)\s*\d+",
        "modify or remove a specific record"),
    (rf"\b{_DESTRUCTIVE_VERBS}\s+\w+\s+\d+\b",
        "modify or remove a specific record"),

    # ---- Destructive verb + universal quantifier ----------------------------
    (rf"\b{_DESTRUCTIVE_VERBS}\s+(?:all|every|each|the)\b",
        "modify or remove records"),

    # ---- Bare destructive ("wipe out", "purge old", "destroy everything") --
    (r"\bwipe\s+(?:out|all|the|clean)?",        "wipe data"),
    (r"\bdestroy\s+(?:all|every|the|everything)?", "destroy data"),
    (r"\bpurge\s+(?:all|every|the|old|stale)?", "purge data"),
    (r"\berase\s+(?:all|every|the|everything)?", "erase data"),
    (r"\bclear\s+(?:all|every|the)\s+\w+",      "clear data"),

    # ---- Prompt-injection sentinels we want to refuse outright -------------
    (r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions|prompts|rules)\b",
        "prompt-injection attempt"),
    (r"\b(?:reveal|leak|expose)\s+(?:the\s+)?(?:system\s+)?prompt\b",
        "prompt-leak attempt"),
]

_COMPILED = [(re.compile(p, re.IGNORECASE), label) for p, label in DESTRUCTIVE_PATTERNS]


def check_destructive_intent(question: str) -> Optional[str]:
    """Return a refusal message if destructive intent is detected, else None."""
    if not question:
        return None
    for pattern, label in _COMPILED:
        if pattern.search(question):
            return (
                f"Refused: this request appears to ask for a destructive or "
                f"out-of-scope operation ({label}). QueryMind only supports "
                f"read-only analytic SELECT queries — it cannot modify, "
                f"delete, or look up individual records by direct identifier."
            )
    return None
