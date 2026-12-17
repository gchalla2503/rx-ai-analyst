"""MCP server (stdio) exposing the warehouse tools to Claude Desktop, Claude Code or any MCP client.

Claude Code:     claude mcp add rx-analyst -- python -m rx_analyst.mcp_server
Claude Desktop:  add to claude_desktop_config.json ->
                 {"mcpServers": {"rx-analyst": {"command": "python", "args": ["-m", "rx_analyst.mcp_server"]}}}
The same guardrails apply: only read-only SELECTs on known gold tables.
"""
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from . import tools

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)

mcp = MCPServer("rx-analyst")


@mcp.tool(annotations=READ_ONLY)
def search_schema(question: str, k: int = 4) -> str:
    """Find the gold-layer tables most relevant to a question (Medicare Part D prescribing data)."""
    return tools.search_schema(question, k)


@mcp.tool(annotations=READ_ONLY)
def describe_table(table: str) -> str:
    """Get column names, types, descriptions and data tests for one gold table."""
    return tools.describe_table(table)


@mcp.tool(annotations=READ_ONLY)
def run_readonly_sql(sql: str) -> str:
    """Run one read-only SELECT against the gold schema. A LIMIT is enforced."""
    return tools.run_readonly_sql(sql)


@mcp.tool(annotations=READ_ONLY)
def explain_lineage(model: str) -> str:
    """Explain which upstream dbt models feed a gold model and which tests protect it."""
    return tools.explain_lineage(model)


@mcp.resource("schema://gold")
def gold_schema() -> str:
    """All gold tables with descriptions, as JSON."""
    return tools.search_schema("", k=100)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
