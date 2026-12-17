"""Read-only warehouse connections: DuckDB (demo / local) or Snowflake."""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass

from . import config


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]


class DuckDBWarehouse:
    dialect = "duckdb"

    def __init__(self, path: str = config.DUCKDB_PATH, timeout_s: float = config.QUERY_TIMEOUT_S):
        import duckdb

        # read_only + no file/network access: even a guardrail bypass can't write or read files
        self.con = duckdb.connect(path, read_only=True, config={"enable_external_access": False})
        self.timeout_s = timeout_s
        self._lock = threading.Lock()

    def query(self, sql: str) -> QueryResult:
        with self._lock:
            cur = self.con.cursor()
            timer = threading.Timer(self.timeout_s, cur.interrupt)
            timer.start()
            try:
                cur.execute(sql)
                cols = [d[0] for d in cur.description]
                return QueryResult(cols, cur.fetchall())
            finally:
                timer.cancel()
                cur.close()


class SnowflakeWarehouse:
    dialect = "snowflake"

    def __init__(self, timeout_s: float = config.QUERY_TIMEOUT_S):
        import snowflake.connector

        self.con = snowflake.connector.connect(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            password=os.getenv("SNOWFLAKE_PASSWORD"),
            role=os.getenv("SNOWFLAKE_ROLE", "RX_READER"),
            warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "RX_WH"),
            database=os.getenv("SNOWFLAKE_DATABASE", "RX_LAKEHOUSE"),
            schema="GOLD",
            session_parameters={"STATEMENT_TIMEOUT_IN_SECONDS": int(timeout_s), "QUERY_TAG": "rx-ai-analyst"},
        )

    def query(self, sql: str) -> QueryResult:
        with self.con.cursor() as cur:
            cur.execute(sql)
            return QueryResult([d[0].lower() for d in cur.description], cur.fetchall())


def get_warehouse(kind: str = config.WAREHOUSE):
    return SnowflakeWarehouse() if kind == "snowflake" else DuckDBWarehouse()
