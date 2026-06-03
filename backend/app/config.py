"""Persistent JSON-backed runtime config.

Three small JSON files in <repo>/data/:
  guardrails.json   — validator knobs (block destructive, max row limit, ...)
  model.json        — LLM provider / model / temperature
  schema_meta.json  — per-column human descriptions + sensitive flag

All three are loaded on first read and cached. Writes update both
the file and the in-memory cache.
"""

import json
from pathlib import Path
from threading import Lock
from typing import Any

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
REPO_ROOT = BACKEND.parent
DATA_DIR = REPO_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

GUARDRAILS_PATH = DATA_DIR / "guardrails.json"
MODEL_PATH = DATA_DIR / "model.json"
SCHEMA_META_PATH = DATA_DIR / "schema_meta.json"

_lock = Lock()

DEFAULT_GUARDRAILS = {
    "block_destructive": True,
    "max_row_limit": 1000,
    "auto_limit": True,
}

DEFAULT_MODEL = {
    "provider": "groq",
    "model": "llama-3.3-70b-versatile",
    "temperature": 0.0,
    "max_tokens": 1024,
    "dialect": "sqlite",
}

DEFAULT_SCHEMA_META: dict[str, dict[str, Any]] = {
    # key = "table.column"; value = {description, sensitive}
}


def _read(path: Path, default: dict) -> dict:
    if not path.exists():
        path.write_text(json.dumps(default, indent=2), encoding="utf-8")
        return dict(default)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return dict(default)


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# Guardrails
# ---------------------------------------------------------------------------
def get_guardrails() -> dict:
    with _lock:
        return _read(GUARDRAILS_PATH, DEFAULT_GUARDRAILS)


def set_guardrails(new_cfg: dict) -> dict:
    with _lock:
        current = _read(GUARDRAILS_PATH, DEFAULT_GUARDRAILS)
        current.update({k: v for k, v in new_cfg.items() if k in DEFAULT_GUARDRAILS})
        _write(GUARDRAILS_PATH, current)
        return current


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
def get_model_config() -> dict:
    with _lock:
        return _read(MODEL_PATH, DEFAULT_MODEL)


def set_model_config(new_cfg: dict) -> dict:
    with _lock:
        current = _read(MODEL_PATH, DEFAULT_MODEL)
        current.update({k: v for k, v in new_cfg.items() if k in DEFAULT_MODEL})
        _write(MODEL_PATH, current)
        return current


# ---------------------------------------------------------------------------
# Schema metadata (descriptions + sensitive flag per column)
# ---------------------------------------------------------------------------
def get_schema_meta() -> dict:
    with _lock:
        return _read(SCHEMA_META_PATH, DEFAULT_SCHEMA_META)


def upsert_column_meta(table: str, column: str, description: str | None = None,
                       sensitive: bool | None = None) -> dict:
    key = f"{table}.{column}"
    with _lock:
        meta = _read(SCHEMA_META_PATH, DEFAULT_SCHEMA_META)
        entry = meta.get(key, {"description": "", "sensitive": False})
        if description is not None:
            entry["description"] = description
        if sensitive is not None:
            entry["sensitive"] = bool(sensitive)
        meta[key] = entry
        _write(SCHEMA_META_PATH, meta)
        return entry


def sensitive_columns() -> set[str]:
    """Return the set of 'table.column' keys flagged as sensitive."""
    meta = get_schema_meta()
    return {k for k, v in meta.items() if v.get("sensitive")}
