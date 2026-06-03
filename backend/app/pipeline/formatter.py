"""Result formatter — one-sentence NL summary of a result set."""

import json

from app.config import get_model_config
from app.pipeline.sql_generator import _client

SUMMARY_SYSTEM = (
    "You write one short sentence summarising a SQL result for a "
    "business user. No markdown, no preamble — just the sentence. "
    "If the result is empty, say so clearly."
)


def summarize_results(
    question: str,
    sql: str,
    rows: list[dict],
    columns: list[str],
    max_rows_in_prompt: int = 5,
) -> str:
    if not rows:
        return "No matching rows."

    preview = rows[:max_rows_in_prompt]
    user_prompt = (
        f"User question: {question}\n"
        f"SQL: {sql}\n"
        f"Columns: {columns}\n"
        f"Total rows returned: {len(rows)}\n"
        f"First rows (up to {max_rows_in_prompt}): {json.dumps(preview, default=str)}\n\n"
        f"Write a single sentence (max 30 words) describing what this result shows."
    )

    try:
        cfg = get_model_config()
        resp = _client.chat.completions.create(
            model=cfg["model"],
            messages=[
                {"role": "system", "content": SUMMARY_SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=120,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception:
        return f"Returned {len(rows)} row(s) with columns {columns}."
