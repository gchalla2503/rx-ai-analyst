"""Tool implementations shared by the agent loop and the MCP server."""
from __future__ import annotations

import json

from .guardrails import enforce


def search_schema(question: str, k: int = 5) -> str:
    """Return the k most relevant gold models/columns from the FAISS metadata index."""
    # TODO: load FAISS index + docs built by index_metadata.py and query it
    raise NotImplementedError


def describe_table(table: str) -> str:
    """Return columns, types, descriptions and tests for one gold table."""
    raise NotImplementedError


def run_readonly_sql(sql: str) -> str:
    """Validate with guardrails, execute with the read-only role, return JSON rows."""
    safe_sql = enforce(sql)
    # TODO: execute against DuckDB or Snowflake depending on WAREHOUSE env var
    return json.dumps({"sql": safe_sql, "rows": []})


def explain_lineage(model: str) -> str:
    """Return upstream models/sources for a dbt model from manifest.json."""
    raise NotImplementedError


TOOL_FUNCS = {
    "search_schema": search_schema,
    "describe_table": describe_table,
    "run_readonly_sql": run_readonly_sql,
    "explain_lineage": explain_lineage,
}

TOOL_SCHEMAS = [
    {
        "name": "search_schema",
        "description": "Find the gold-layer tables and columns most relevant to a question. Call this first.",
        "input_schema": {
            "type": "object",
            "properties": {"question": {"type": "string"}, "k": {"type": "integer"}},
            "required": ["question"],
            "additionalProperties": False,
        },
    },
    {
        "name": "describe_table",
        "description": "Get columns, types and descriptions for one gold table.",
        "input_schema": {
            "type": "object",
            "properties": {"table": {"type": "string"}},
            "required": ["table"],
            "additionalProperties": False,
        },
    },
    {
        "name": "run_readonly_sql",
        "description": "Run one read-only SELECT against the GOLD schema. Returns rows as JSON or an error to fix.",
        "input_schema": {
            "type": "object",
            "properties": {"sql": {"type": "string"}},
            "required": ["sql"],
            "additionalProperties": False,
        },
    },
    {
        "name": "explain_lineage",
        "description": "Explain which upstream dbt models and sources feed a gold model.",
        "input_schema": {
            "type": "object",
            "properties": {"model": {"type": "string"}},
            "required": ["model"],
            "additionalProperties": False,
        },
    },
]
