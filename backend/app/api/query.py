"""POST /api/query — full pipeline with audit logging."""

import time

from fastapi import APIRouter

from app.logging_db import log_query
from app.models.schemas import QueryRequest, QueryResponse
from app.pipeline.classifier import classify_sql
from app.pipeline.executor import execute_sql
from app.pipeline.formatter import summarize_results
from app.pipeline.intent_guard import check_destructive_intent
from app.pipeline.sql_generator import generate_sql
from app.pipeline.validator import validate_sql

router = APIRouter()


def _finish(
    *,
    question: str,
    started: float,
    sql: str | None = None,
    rows: list[dict] | None = None,
    columns: list[str] | None = None,
    row_count: int = 0,
    nl_summary: str | None = None,
    query_type: str | None = None,
    error: str | None = None,
    status: str = "ok",
) -> QueryResponse:
    latency_ms = int((time.perf_counter() - started) * 1000)
    try:
        log_query(
            question=question, sql=sql, query_type=query_type,
            row_count=row_count, latency_ms=latency_ms,
            status=status, error=error,
        )
    except Exception:
        pass  # logging failures must not break the response
    return QueryResponse(
        question=question, sql=sql, rows=rows or [],
        columns=columns or [], row_count=row_count, nl_summary=nl_summary,
        latency_ms=latency_ms, query_type=query_type, error=error,
    )


@router.post("/api/query", response_model=QueryResponse)
async def run_query(req: QueryRequest) -> QueryResponse:
    started = time.perf_counter()

    refusal = check_destructive_intent(req.question)
    if refusal:
        return _finish(question=req.question, started=started,
                       error=refusal, status="refused")

    try:
        gen = generate_sql(req.question)
    except Exception as e:
        return _finish(question=req.question, started=started,
                       error=f"sql_generation_failed: {e}", status="error")

    v = validate_sql(gen.sql)
    if not v.valid:
        return _finish(question=req.question, started=started,
                       sql=gen.sql, error=v.error, status="blocked")

    exec_result = execute_sql(v.sanitized_sql)
    if exec_result.error:
        return _finish(question=req.question, started=started,
                       sql=v.sanitized_sql, error=exec_result.error,
                       status="error")

    query_type = classify_sql(v.sanitized_sql)
    nl_summary = summarize_results(
        req.question, v.sanitized_sql,
        exec_result.rows, exec_result.columns,
    )

    return _finish(
        question=req.question, started=started,
        sql=v.sanitized_sql, rows=exec_result.rows,
        columns=exec_result.columns, row_count=exec_result.row_count,
        nl_summary=nl_summary, query_type=query_type,
        status="ok",
    )
