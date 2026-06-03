"""Few-shot examples retriever.

Loads the curated `examples.json`, embeds each question, stores them in a
local ChromaDB collection, and exposes `retrieve_examples(question, k)` to
find the most similar past Q->SQL pairs for a new user question.

The Chroma collection is persistent — on subsequent runs we re-use it
unless the JSON file changes (we detect that by row count).
"""

import json
from pathlib import Path
from typing import Optional

import chromadb

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent.parent
REPO_ROOT = BACKEND.parent

EXAMPLES_PATH = REPO_ROOT / "data" / "examples.json"
CHROMA_DIR = REPO_ROOT / "data" / "chroma"
COLLECTION = "querymind_examples"


def _load_examples() -> list[dict]:
    if not EXAMPLES_PATH.exists():
        return []
    with open(EXAMPLES_PATH, encoding="utf-8") as f:
        return json.load(f)


def _build_client():
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_DIR))


def _ensure_collection():
    """Create / refresh the Chroma collection from the JSON file."""
    client = _build_client()
    examples = _load_examples()

    # If the count already matches, skip the re-index.
    try:
        existing = client.get_collection(COLLECTION)
        if existing.count() == len(examples):
            return existing
        # Counts differ -> wipe and rebuild.
        client.delete_collection(COLLECTION)
    except Exception:
        pass

    coll = client.create_collection(
        name=COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )

    if examples:
        coll.add(
            ids=[str(ex["id"]) for ex in examples],
            documents=[ex["question"] for ex in examples],
            metadatas=[
                {
                    "sql": ex["sql"],
                    "query_type": ex.get("query_type", "UNKNOWN"),
                }
                for ex in examples
            ],
        )
    return coll


# Initialise at import — embeddings are computed once per process.
_collection = _ensure_collection()


def retrieve_examples(
    question: str,
    k: int = 5,
    query_type: Optional[str] = None,
) -> list[dict]:
    """Return the top-k most similar curated examples to the question.

    Each item: { 'question': str, 'sql': str, 'query_type': str, 'distance': float }
    """
    if not question.strip() or _collection.count() == 0:
        return []

    where = {"query_type": query_type} if query_type else None
    result = _collection.query(
        query_texts=[question],
        n_results=min(k, _collection.count()),
        where=where,
    )

    out: list[dict] = []
    docs = result["documents"][0] if result["documents"] else []
    metas = result["metadatas"][0] if result["metadatas"] else []
    dists = result["distances"][0] if result.get("distances") else [None] * len(docs)
    for doc, meta, dist in zip(docs, metas, dists):
        out.append(
            {
                "question": doc,
                "sql": meta.get("sql", ""),
                "query_type": meta.get("query_type", "UNKNOWN"),
                "distance": dist,
            }
        )
    return out


def add_example(question: str, sql: str, query_type: str = "UNKNOWN") -> int:
    """Append a new example (used by the Admin UI in Phase 8)."""
    examples = _load_examples()
    next_id = max((e["id"] for e in examples), default=0) + 1
    examples.append(
        {"id": next_id, "query_type": query_type, "question": question, "sql": sql}
    )
    EXAMPLES_PATH.write_text(json.dumps(examples, indent=2), encoding="utf-8")

    _collection.add(
        ids=[str(next_id)],
        documents=[question],
        metadatas=[{"sql": sql, "query_type": query_type}],
    )
    return next_id


def delete_example(example_id: int) -> bool:
    examples = _load_examples()
    new_examples = [e for e in examples if e["id"] != example_id]
    if len(new_examples) == len(examples):
        return False
    EXAMPLES_PATH.write_text(json.dumps(new_examples, indent=2), encoding="utf-8")
    try:
        _collection.delete(ids=[str(example_id)])
    except Exception:
        pass
    return True


def list_examples() -> list[dict]:
    return _load_examples()
