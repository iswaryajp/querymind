"""QueryMind FastAPI application — entrypoint.

Run from backend/:
    uvicorn app.main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.query import router as query_router

app = FastAPI(
    title="QueryMind API",
    description="Text-to-SQL backend for the QueryMind capstone.",
    version="0.1.0",
)

# CORS — allow the Next.js dev server (Phase 7) to talk to us.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"service": "QueryMind", "status": "ok"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


app.include_router(query_router)
app.include_router(admin_router)
