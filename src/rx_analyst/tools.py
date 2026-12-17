"""Tool implementations shared by the agent loop, the MCP server and the evals."""
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache

from . import config
from .guardrails import UnsafeSQLError, enforce
from .metadata import load_metadata
from .retriever import get_retriever
from .warehouse import get_warehouse

PREVIEW_ROWS = 50


@lru_cache(maxsize=1)
def _meta() -> dict:
    return load_metadata(config.METADATA_PATH)


@lru_cache(maxsize=1)
def _tables() -> dict[str, dict]:
    return {t["name"]: t for t in _meta()["tables"]}


@lru_cache(maxsize=1)
def _retriever():
    return get_retriever(list(_tables().values()), config.RETRIEVER)


@lru_cache(maxsize=1)
def _warehouse():
    return get_warehouse()


def _json_default(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return str(v)


def search_schema(question: str, k: int = 4) -> str:
    hits = _retriever().search(question, k)
    out = [
        {
            "table": f"gold.{t['name']}",
            "description": t["description"],
            "columns": [c["name"] for c in t["columns"]],
            "score": round(score, 3),
        }
        for t, score in hits
    ]
    return json.dumps(out)


def describe_table(table: str) -> str:
    name = table.lower().split(".")[-1]
    t = _tables().get(name)
    if t is None:
        raise ValueError(f"Unknown table '{table}'. Known gold tables: {', '.join(sorted(_tables()))}")
    return json.dumps({k: t[k] for k in ("name", "description", "columns", "tests")})


def explain_lineage(model: str) -> str:
    name = model.lower().split(".")[-1]
    t = _tables().get(name)
    if t is None:
        raise ValueError(f"Unknown model '{model}'.")
    return json.dumps({"model": name, "built_from": t["upstream"], "tests": t["tests"]})


def execute_sql(sql: str) -> tuple[str, list[str], list[tuple]]:
    """Guard + execute. Returns (sql actually executed, columns, all rows)."""
    wh = _warehouse()
    safe = enforce(sql, allowed_tables=set(_tables()), dialect=wh.dialect, max_rows=config.MAX_ROWS)
    res = wh.query(safe)
    return safe, res.columns, res.rows


def run_readonly_sql(sql: str) -> str:
    safe, cols, rows = execute_sql(sql)
    return json.dumps(
        {
            "sql_executed": safe,
            "columns": cols,
            "row_count": len(rows),
            "rows": [list(r) for r in rows[:PREVIEW_ROWS]],
            "truncated": len(rows) > PREVIEW_ROWS,
        },
        default=_json_default,
    )


TOOL_FUNCS = {
    "search_schema": search_schema,
    "describe_table": describe_table,
    "run_readonly_sql": run_readonly_sql,
    "explain_lineage": explain_lineage,
}

TOOL_SCHEMAS = [
    {
        "name": "search_schema",
        "description": "Find the gold-layer tables most relevant to a question. Returns table names, descriptions "
        "and column names. Call this first for every new question.",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "The user's question or key terms"},
                "k": {"type": "integer", "description": "Number of tables to return (default 4)"},
            },
            "required": ["question"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "describe_table",
        "description": "Get column names, types, descriptions and data tests for one gold table.",
        "input_schema": {
            "type": "object",
            "properties": {"table": {"type": "string"}},
            "required": ["table"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "run_readonly_sql",
        "description": "Run one read-only SELECT against the gold schema. Only known gold tables are allowed; a "
        "LIMIT is enforced. Returns columns and up to 50 rows, or an error message to fix and retry.",
        "input_schema": {
            "type": "object",
            "properties": {"sql": {"type": "string"}},
            "required": ["sql"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "explain_lineage",
        "description": "Explain which upstream dbt models feed a gold model and which data tests protect it.",
        "input_schema": {
            "type": "object",
            "properties": {"model": {"type": "string"}},
            "required": ["model"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

__all__ = ["TOOL_FUNCS", "TOOL_SCHEMAS", "UnsafeSQLError", "execute_sql"]
