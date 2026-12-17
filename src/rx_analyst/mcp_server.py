"""Expose the warehouse tools over MCP (stdio) for Claude Desktop / Claude Code."""
from mcp.server.fastmcp import FastMCP

from . import tools

mcp = FastMCP("rx-analyst")


@mcp.tool()
def search_schema(question: str, k: int = 5) -> str:
    """Find gold-layer tables and columns relevant to a question."""
    return tools.search_schema(question, k)


@mcp.tool()
def describe_table(table: str) -> str:
    """Get columns, types and descriptions for one gold table."""
    return tools.describe_table(table)


@mcp.tool()
def run_readonly_sql(sql: str) -> str:
    """Run one read-only SELECT against the GOLD schema."""
    return tools.run_readonly_sql(sql)


@mcp.tool()
def explain_lineage(model: str) -> str:
    """Explain upstream dbt models and sources for a gold model."""
    return tools.explain_lineage(model)


if __name__ == "__main__":
    mcp.run()
