"""SQL guardrails, applied to every query before it reaches the warehouse.

Defense in depth: the warehouse connection is also read-only (DuckDB read_only +
no external access; Snowflake RX_READER role with SELECT on GOLD only).
"""
from __future__ import annotations

import sqlglot
from sqlglot import exp

ALLOWED_SCHEMAS = {"gold"}
MAX_ROWS = 1000

_FORBIDDEN_NODES = tuple(
    getattr(exp, name)
    for name in ("Insert", "Update", "Delete", "Merge", "Create", "Drop", "Alter", "Command", "Copy",
                 "Pragma", "Set", "Use", "Attach", "Detach", "TruncateTable", "Grant", "Install", "LoadData")
    if hasattr(exp, name)
)
# Table functions / scalar functions that read files, URLs or run nested SQL.
_FORBIDDEN_FUNC_PREFIXES = ("read_", "glob", "query", "sniff_", "parquet_", "iceberg_", "delta_scan", "http",
                            "system$", "getenv", "current_setting", "load_")


class UnsafeSQLError(ValueError):
    pass


def _func_name(node: exp.Expression) -> str:
    if isinstance(node, exp.Anonymous):
        return str(node.name).lower()
    return (node.sql_name() or type(node).__name__).lower()


def enforce(sql: str, allowed_tables: set[str] | None = None, dialect: str = "duckdb", max_rows: int = MAX_ROWS) -> str:
    """Return a safe, LIMITed version of `sql` or raise UnsafeSQLError explaining why."""
    try:
        statements = [s for s in sqlglot.parse(sql, read=dialect) if s is not None]
    except sqlglot.errors.ParseError as err:
        raise UnsafeSQLError(f"Could not parse SQL: {err}") from err
    if len(statements) != 1:
        raise UnsafeSQLError("Exactly one statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        raise UnsafeSQLError("Only SELECT queries are allowed.")
    if bad := next(tree.find_all(*_FORBIDDEN_NODES), None):
        raise UnsafeSQLError(f"{type(bad).__name__} is not allowed.")

    for fn in tree.find_all(exp.Func):
        name = _func_name(fn)
        if name.startswith(_FORBIDDEN_FUNC_PREFIXES) or type(fn).__name__.startswith("Read"):
            raise UnsafeSQLError(f"Function '{name}' is not allowed (file, network or system access).")

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    allowed = {t.lower() for t in allowed_tables} if allowed_tables is not None else None
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise UnsafeSQLError("Table functions are not allowed.")
        name = table.name.lower()
        if any(ch in name for ch in "./\\:"):
            raise UnsafeSQLError(f"File or URL references like '{table.name}' are not allowed.")
        db = (table.db or "").lower()
        if not db and name in cte_names:
            continue
        if db and db not in ALLOWED_SCHEMAS:
            raise UnsafeSQLError(f"Schema '{db}' is not allowed. Query the gold schema only.")
        if table.catalog:
            raise UnsafeSQLError("Cross-database references are not allowed.")
        if allowed is not None and name not in allowed:
            raise UnsafeSQLError(f"Unknown table '{name}'. Use search_schema to find gold tables.")
        if not db:
            table.set("db", exp.to_identifier("gold"))

    limit = tree.args.get("limit")
    if limit is None:
        tree = tree.limit(max_rows)
    else:
        try:
            if int(limit.expression.name) > max_rows:
                tree = tree.limit(max_rows)
        except (AttributeError, ValueError):
            tree = tree.limit(max_rows)
    return tree.sql(dialect=dialect)
