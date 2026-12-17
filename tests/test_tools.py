"""Tools against the bundled demo warehouse (demo/rx_demo.duckdb + demo/metadata.json)."""
import json

import pytest

from rx_analyst import tools
from rx_analyst.guardrails import UnsafeSQLError


def test_search_schema_finds_savings_mart():
    hits = json.loads(tools.search_schema("brand generic savings opportunity"))
    assert hits[0]["table"] == "gold.mart_brand_generic_opportunity"


def test_search_schema_finds_specialty_mart():
    hits = json.loads(tools.search_schema("spend by specialty and state"))
    assert hits[0]["table"] == "gold.mart_spend_by_specialty"


def test_describe_table_has_columns_and_tests():
    t = json.loads(tools.describe_table("gold.fct_prescriptions"))
    assert "total_drug_cost" in {c["name"] for c in t["columns"]}
    assert t["tests"]


def test_describe_unknown_table():
    with pytest.raises(ValueError):
        tools.describe_table("nope")


def test_lineage():
    assert "slv_prescriptions" in json.loads(tools.explain_lineage("fct_prescriptions"))["built_from"]


def test_run_readonly_sql_returns_rows():
    out = json.loads(tools.run_readonly_sql("select count(*) as n from fct_prescriptions"))
    assert out["rows"][0][0] > 0
    assert "gold.fct_prescriptions" in out["sql_executed"].lower()


def test_run_readonly_sql_blocks_file_access():
    with pytest.raises(UnsafeSQLError):
        tools.run_readonly_sql("select * from read_csv('/etc/passwd')")


def test_connection_itself_is_read_only():
    # Even if a statement slipped past the guardrails, the DuckDB connection refuses writes.
    with pytest.raises(Exception, match="(?i)read.only|cannot|permission"):
        tools._warehouse().query("create table gold.x as select 1")
