"""SQL guardrails: only single SELECT statements against the allowed schema, with a LIMIT."""
from __future__ import annotations

import sqlglot
from sqlglot import exp

ALLOWED_SCHEMAS = {"gold"}
MAX_ROWS = 1000


class UnsafeSQLError(ValueError):
    pass


def enforce(sql: str, dialect: str = "snowflake") -> str:
    statements = sqlglot.parse(sql, read=dialect)
    if len(statements) != 1 or statements[0] is None:
        raise UnsafeSQLError("Exactly one statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union)):
        raise UnsafeSQLError("Only SELECT queries are allowed.")
    for table in tree.find_all(exp.Table):
        if table.db and table.db.lower() not in ALLOWED_SCHEMAS:
            raise UnsafeSQLError(f"Schema '{table.db}' is not allowed.")
    if isinstance(tree, exp.Select) and not tree.args.get("limit"):
        tree = tree.limit(MAX_ROWS)
    return tree.sql(dialect=dialect)
