"""LLM-backed SQL generation."""

import re
from dataclasses import dataclass

from dotenv import load_dotenv
from groq import Groq

from app.config import get_model_config
from app.pipeline import schema_loader
from app.pipeline.examples import retrieve_examples

load_dotenv()

_client = Groq()


SYSTEM_PROMPT = """You are an expert SQLite query writer.

Rules:
1. Generate a SINGLE SQLite SELECT statement. Never INSERT, UPDATE, DELETE,
   DROP, ALTER, ATTACH, PRAGMA, or any DDL.
2. Return ONLY the SQL — no markdown fences, no comments, no explanation.
3. Use only tables and columns from the schema below.
4. Always include a LIMIT clause (default 100 if unsure).
5. For "revenue" use SUM(orders.total_amount).
   For "gross sales" use SUM(order_items.quantity * order_items.unit_price).
6. SQLite date functions: date('now'), date('now','-7 days'),
   date('now','start of month'), strftime('%Y', col), strftime('%m', col).
"""


@dataclass
class SQLGenResult:
    sql: str
    raw: str
    model: str


def _strip_markdown_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    return text.strip().rstrip(";").strip()


def _build_user_prompt(question: str, examples: list[dict] | None = None) -> str:
    schema_text: str = schema_loader.SCHEMA_TEXT          # lazy
    dictionary_text: str = schema_loader.DICTIONARY_TEXT  # lazy

    sections: list[str] = []
    sections.append("Schema:\n" + schema_text)
    if dictionary_text:
        sections.append("Column descriptions:\n" + dictionary_text[:3000])
    if examples:
        ex_block = "\n\n".join(
            f"Q: {ex['question']}\nSQL: {ex['sql']}" for ex in examples
        )
        sections.append("Examples:\n" + ex_block)
    sections.append(f"Question: {question}\nSQL:")
    return "\n\n".join(sections)


def generate_sql(
    question: str,
    examples: list[dict] | None = None,
    k_examples: int = 5,
) -> SQLGenResult:
    """Call the LLM (settings from config.json) and return the generated SQL."""
    cfg = get_model_config()
    model = cfg["model"]
    temperature = float(cfg["temperature"])
    max_tokens = int(cfg["max_tokens"])

    if examples is None:
        examples = retrieve_examples(question, k=k_examples)

    user_prompt = _build_user_prompt(question, examples)

    resp = _client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    raw = resp.choices[0].message.content or ""
    sql = _strip_markdown_fences(raw)
    return SQLGenResult(sql=sql, raw=raw, model=model)
