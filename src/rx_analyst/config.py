"""Runtime settings from environment variables (.env supported)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]

MODEL = os.getenv("RX_MODEL", "claude-opus-5-5")
EFFORT = os.getenv("RX_EFFORT", "medium")
WAREHOUSE = os.getenv("WAREHOUSE", "duckdb")  # duckdb | snowflake
DUCKDB_PATH = os.getenv("DUCKDB_PATH", str(ROOT / "demo" / "rx_demo.duckdb"))
METADATA_PATH = os.getenv("METADATA_PATH", str(ROOT / "demo" / "metadata.json"))
RETRIEVER = os.getenv("RX_RETRIEVER", "bm25")  # bm25 | embeddings
QUERY_LOG = os.getenv("RX_QUERY_LOG", str(ROOT / "query_log.jsonl"))
MAX_ROWS = int(os.getenv("RX_MAX_ROWS", "1000"))
QUERY_TIMEOUT_S = float(os.getenv("RX_QUERY_TIMEOUT_S", "30"))

# USD per million tokens, used for cost reporting only. Check current pricing at
# https://www.anthropic.com/pricing before quoting numbers.
PRICING = {
    "claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write": 5.00},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write": 2.50},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125},
}
