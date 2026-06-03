"""Admin endpoints — schema, examples, logs, guardrails, model config."""

import sqlite3
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import (
    get_guardrails, set_guardrails,
    get_model_config, set_model_config,
    get_schema_meta, upsert_column_meta,
)
from app.logging_db import list_logs, log_stats
from app.pipeline import examples as examples_mod

router = APIRouter(prefix="/api/admin")

# ----------------------------------------------------------------------------
# 1. Schema panel
# ----------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent.parent
REPO_ROOT = BACKEND.parent
DB_PATH = REPO_ROOT / "data" / "querymind.db"


class SchemaColumnPatch(BaseModel):
    table: str
    column: str
    description: Optional[str] = None
    sensitive: Optional[bool] = None


@router.get("/schema")
async def get_schema():
    con = sqlite3.connect(DB_PATH)
    tables = [
        r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    meta = get_schema_meta()
    out: list[dict] = []
    for t in tables:
        for c in con.execute(f"PRAGMA table_info({t})"):
            key = f"{t}.{c[1]}"
            entry = meta.get(key, {})
            out.append({
                "table": t,
                "column": c[1],
                "type": c[2],
                "not_null": bool(c[3]),
                "pk": bool(c[5]),
                "description": entry.get("description", ""),
                "sensitive": bool(entry.get("sensitive", False)),
            })
    con.close()
    return {"columns": out}


@router.patch("/schema")
async def patch_schema(body: SchemaColumnPatch):
    entry = upsert_column_meta(
        body.table, body.column,
        description=body.description, sensitive=body.sensitive,
    )
    return {"ok": True, "entry": entry}


# ----------------------------------------------------------------------------
# 2. Examples panel
# ----------------------------------------------------------------------------
class ExampleIn(BaseModel):
    question: str
    sql: str
    query_type: str = "UNKNOWN"


@router.get("/examples")
async def get_examples():
    return {"examples": examples_mod.list_examples()}


@router.post("/examples")
async def add_example(body: ExampleIn):
    new_id = examples_mod.add_example(body.question, body.sql, body.query_type)
    return {"ok": True, "id": new_id}


@router.delete("/examples/{example_id}")
async def delete_example(example_id: int):
    ok = examples_mod.delete_example(example_id)
    if not ok:
        raise HTTPException(404, "example not found")
    return {"ok": True}


# ----------------------------------------------------------------------------
# 3. Logs panel
# ----------------------------------------------------------------------------
@router.get("/logs")
async def get_logs(
    limit: int = 100, offset: int = 0,
    status: Optional[str] = None, q: Optional[str] = None,
):
    return {
        "logs": list_logs(limit=limit, offset=offset, status=status, q=q),
        "stats": log_stats(),
    }


# ----------------------------------------------------------------------------
# 4. Guardrails panel
# ----------------------------------------------------------------------------
class GuardrailsIn(BaseModel):
    block_destructive: Optional[bool] = None
    max_row_limit: Optional[int] = None
    auto_limit: Optional[bool] = None


@router.get("/guardrails")
async def read_guardrails():
    return get_guardrails()


@router.post("/guardrails")
async def write_guardrails(body: GuardrailsIn):
    payload = {k: v for k, v in body.model_dump().items() if v is not None}
    return set_guardrails(payload)


# ----------------------------------------------------------------------------
# 5. Model config panel
# ----------------------------------------------------------------------------
class ModelConfigIn(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    dialect: Optional[str] = None


@router.get("/config")
async def read_config():
    return get_model_config()


@router.post("/config")
async def write_config(body: ModelConfigIn):
    payload = {k: v for k, v in body.model_dump().items() if v is not None}
    return set_model_config(payload)
