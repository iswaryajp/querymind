"""Pydantic request/response schemas for the QueryMind API."""

from typing import Optional

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """Body of POST /api/query."""

    question: str = Field(..., min_length=1, max_length=500,
                          description="Natural-language question from the user.")


class QueryResponse(BaseModel):
    """Response of POST /api/query — the full pipeline result."""

    question: str
    sql: Optional[str] = None
    rows: list[dict] = []
    columns: list[str] = []
    row_count: int = 0
    nl_summary: Optional[str] = None
    latency_ms: int = 0
    query_type: Optional[str] = None
    error: Optional[str] = None


# --- Admin endpoints (Phase 8) ---


class SchemaColumn(BaseModel):
    table: str
    column: str
    type: str
    description: Optional[str] = None
    sensitive: bool = False


class ExampleItem(BaseModel):
    id: Optional[int] = None
    question: str
    sql: str
    query_type: Optional[str] = None


class LogItem(BaseModel):
    id: int
    question: str
    sql: Optional[str]
    status: str
    latency_ms: int
    row_count: int
    error: Optional[str]
    created_at: str


class GuardrailsConfig(BaseModel):
    block_destructive: bool = True
    max_row_limit: int = 1000
    allowed_tables: Optional[list[str]] = None


class ModelConfig(BaseModel):
    provider: str = "groq"
    model: str = "llama-3.3-70b-versatile"
    temperature: float = 0.0
    max_tokens: int = 1024
