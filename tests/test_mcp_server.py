import asyncio

from rx_analyst.mcp_server import mcp


def test_mcp_exposes_tools():
    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert names == {"search_schema", "describe_table", "run_readonly_sql", "explain_lineage"}
