# rx-ai-analyst — Text-to-SQL + RAG Agent and MCP Server for a Pharmacy Warehouse

![CI](https://github.com/gchalla2503/rx-ai-analyst/actions/workflows/ci.yml/badge.svg)

Ask questions about Medicare Part D prescribing in plain English and get a **correct, auditable SQL answer**. The agent retrieves the right tables from dbt metadata (RAG), writes and runs read-only SQL against the gold layer of [rx-lakehouse](https://github.com/gchalla2503/rx-lakehouse), checks its own results, and explains the answer. The same tools are exposed as an **MCP server**, so Claude Desktop or Claude Code can query the warehouse directly.

> _"Top 10 cardiologists in Texas by brand-name spend in 2023, and what share of their claims were generics?"_

![demo](docs/images/demo.gif)

## Architecture

```mermaid
flowchart LR
  U[Analyst] --> UI[Streamlit chat]
  CD[Claude Desktop / Claude Code] --> MCP[MCP server]
  UI --> AG[Agent loop<br/>Claude via Anthropic SDK]
  MCP --> T
  AG --> T[Tools]
  T --> S[search_schema<br/>FAISS over dbt docs]
  T --> D[describe_table]
  T --> Q[run_readonly_sql<br/>sqlglot guardrails]
  T --> L[explain_lineage<br/>dbt manifest]
  Q --> W[(Snowflake / DuckDB<br/>GOLD schema, read-only role)]
  AG --> LOG[(Query log)]
```

## Tech stack
Python · Anthropic Python SDK (Claude) · FAISS + sentence-transformers · sqlglot · MCP Python SDK · Snowflake / DuckDB · dbt artifacts · Streamlit · pytest · GitHub Actions · _(optional)_ Amazon Bedrock

## How it works
1. **Index:** `index_metadata.py` reads dbt `manifest.json` + `catalog.json`, builds one document per model/column (description, tests, lineage), embeds them and stores a FAISS index.
2. **Retrieve:** `search_schema` returns the top-k relevant gold tables/columns for the question.
3. **Generate + execute:** the agent drafts SQL, calls `run_readonly_sql`, reads errors or results, and retries if needed.
4. **Guard:** every statement is parsed with `sqlglot`; only `SELECT` against the `GOLD` schema is allowed, a `LIMIT` is enforced, and the connection uses a read-only role with a statement timeout.
5. **Log:** question, SQL, row count, latency and token cost are written to a query log for audit.

## Quickstart
```bash
pip install -e ".[rag,ui,dev]"      # add ,snowflake to query Snowflake
cp .env.example .env              # add ANTHROPIC_API_KEY (or run `ant auth login`)
python -m rx_analyst.index_metadata --manifest ../rx-lakehouse/dbt/rx_lakehouse/target
streamlit run src/rx_analyst/app.py
```
MCP: add `python -m rx_analyst.mcp_server` as a local MCP server in Claude Desktop or Claude Code.

## Evaluation
`evals/golden_questions.yaml` holds questions with reference SQL. `python -m evals.run_evals` executes both and compares result sets.

| Configuration | Execution accuracy | Median latency | Cost / question |
|---|---|---|---|
| No retrieval (full schema in prompt) | _TBD_ | _TBD_ | _TBD_ |
| With metadata RAG | _TBD_ | _TBD_ | _TBD_ |

## Guardrails
See [docs/guardrails.md](docs/guardrails.md), including red-team prompts the agent refuses (DDL/DML, other schemas, prompt-injection in column comments).

## Author
Geetha Challa · [LinkedIn](<link>) · [Portfolio](https://github.com/gchalla2503)
