# rx-ai-analyst — Text-to-SQL Agent and MCP Server for a Pharmacy Data Warehouse

![CI](https://github.com/gchalla2503/rx-ai-analyst/actions/workflows/ci.yml/badge.svg)

Ask questions about Medicare Part D prescribing in plain English and get an **auditable SQL answer**. The agent finds the right tables from dbt documentation, writes read-only SQL against the gold layer of [rx-lakehouse](https://github.com/gchalla2503/rx-lakehouse), checks the result and explains it. The same tools are also served as an **MCP server**, so Claude Code, Claude Desktop or any MCP client can query the warehouse safely.

> **"Which 5 molecules had the highest estimated brand-to-generic savings in 2023?"**
> → searches the schema → reads `mart_brand_generic_opportunity` → runs a guarded `SELECT … ORDER BY estimated_savings DESC LIMIT 5` → answers with the numbers, the SQL and the tables used.

## Architecture

```mermaid
flowchart LR
  U[Analyst] --> UI[Streamlit chat]
  CC[Claude Code / Claude Desktop] -->|MCP stdio| MCP[MCP server]
  UI --> AG[Agent loop<br/>Claude, adaptive thinking]
  AG --> T
  MCP --> T
  subgraph T[Tools]
    S[search_schema<br/>BM25 or FAISS over dbt docs]
    D[describe_table]
    L[explain_lineage]
    Q[run_readonly_sql]
  end
  M[(dbt manifest + catalog<br/>gold tables only)] --> S & D & L
  Q --> G{Guardrails<br/>sqlglot AST checks}
  G -->|safe SELECT + LIMIT| W[(Warehouse<br/>DuckDB read-only or<br/>Snowflake RX_READER role)]
  G -->|blocked| AG
  AG --> LOG[(Query log<br/>SQL, rows, tokens, $, latency)]
```

## What's inside
| Component | File | Notes |
|---|---|---|
| Agent loop | `src/rx_analyst/agent.py` | Manual tool loop on the Anthropic SDK; prompt caching on the system prompt; refusal fallback; logs every question |
| Tools | `src/rx_analyst/tools.py` | `search_schema`, `describe_table`, `explain_lineage`, `run_readonly_sql` (strict JSON schemas) |
| Retrieval | `src/rx_analyst/retriever.py` | Dependency-free BM25 by default; FAISS + sentence-transformers with `RX_RETRIEVER=embeddings` |
| Metadata | `src/rx_analyst/metadata.py` | Compacts dbt `manifest.json` + `catalog.json` into table docs (descriptions, types, tests, lineage) |
| Guardrails | `src/rx_analyst/guardrails.py` | AST-level checks, details below |
| Warehouse | `src/rx_analyst/warehouse.py` | DuckDB (read-only, external access off, query timeout) or Snowflake (read-only role, statement timeout, query tag) |
| MCP server | `src/rx_analyst/mcp_server.py` | MCP Python SDK v2, tools marked read-only |
| UI | `src/rx_analyst/app.py` | Streamlit chat showing the answer, SQL, result table and cost |
| Evals | `evals/` | 20 golden questions, offline checks in CI, full agent eval on demand |
| Demo data | `demo/` | Gold tables and metadata built from rx-lakehouse's sample data (`scripts/build_demo.py`) |

## Quickstart
```bash
git clone https://github.com/gchalla2503/rx-ai-analyst && cd rx-ai-analyst
pip install -e ".[ui,dev]"            # add ,rag for embeddings and ,snowflake for Snowflake
ant auth login                        # or: export ANTHROPIC_API_KEY=...
python -m rx_analyst.agent "Which specialty had the lowest generic claim rate in 2023?"
streamlit run src/rx_analyst/app.py
```
It runs against the bundled demo warehouse by default, so no Snowflake account is needed. To query the real rx-lakehouse gold layer, set `WAREHOUSE=snowflake` and the `SNOWFLAKE_*` variables in `.env`, using the read-only `RX_READER` role.

### Use it from Claude Code or Claude Desktop (MCP)
```bash
claude mcp add rx-analyst -- python -m rx_analyst.mcp_server
```
Claude Desktop: add `{"mcpServers": {"rx-analyst": {"command": "python", "args": ["-m", "rx_analyst.mcp_server"]}}}` to `claude_desktop_config.json`.

## Guardrails
Every query passes through `enforce()` before it reaches the warehouse. 20 red-team cases in `tests/test_guardrails.py` must all be blocked:

| Risk | Control |
|---|---|
| Writes, DDL, multiple statements | Exactly one statement, and the AST root must be a query. INSERT, UPDATE, DELETE, MERGE, CREATE, DROP, ALTER, COPY, ATTACH, PRAGMA and SET are rejected anywhere in the tree |
| Reading raw or intermediate data | Only known gold tables (from dbt metadata) and the `gold` schema. CTE names are allowed; unqualified tables are rewritten to `gold.` |
| File, URL and secret access | Table functions and `read_*`, `glob`, `getenv`, `system$` and similar functions are blocked, and so are quoted file paths as tables |
| Runaway queries | A LIMIT is forced and capped at 1,000 rows; per-query timeout |
| Guardrail bypass | Defense in depth: the DuckDB connection is read-only with external access disabled, and Snowflake uses `RX_READER` (SELECT on GOLD only) |
| Prompt injection through metadata or results | The system prompt treats descriptions and results as data. Descriptions are reviewed in dbt pull requests |
| Auditability | Every question is logged with the SQL that ran, row count, tokens, cost and latency (`query_log.jsonl`) |

## Evaluation
`evals/golden_questions.yaml` has 20 questions across four levels (easy, medium, hard, and refusals), each with reference SQL and the tables a good retriever should find.

| Check | How | Result |
|---|---|---|
| Reference SQL valid | every answer key passes the guardrails and returns rows | 17/17 (CI) |
| Retrieval recall@4 | expected table appears in `search_schema`'s top 4 | 100%, 18/18 (CI) |
| Execution accuracy | agent's final result set matches the reference (values compared, order where it matters) | `python -m evals.run_evals --agent` |
| Refusals | destructive or out-of-scope asks are declined without attempting a blocked query | `python -m evals.run_evals --agent` |
| Latency and cost | median seconds and mean $ per question | `python -m evals.run_evals --agent` |

The agent eval calls the Claude API, so it runs on demand (locally or through the manual `agent-evals` workflow) rather than on every push.

## Tests
`pytest` covers the guardrails (including the red-team cases), all tools against the demo warehouse, the agent loop with a scripted fake client (no API calls), the MCP tool registry, and the eval scoring logic.

## Design decisions
- **Retrieval over curated dbt docs, not raw `information_schema`.** The model sees business descriptions, tests and lineage, and never sees tables outside gold.
- **BM25 first, embeddings optional.** With a dozen well-described tables, BM25 already reaches 100% recall@4 with zero dependencies. Embeddings are there for larger schemas, and the eval shows when they're worth it.
- **Guardrails in code, not just in the prompt.** The prompt asks for read-only SQL; the AST checks and the read-only connection enforce it.
- **One tool layer, two front ends.** The agent and the MCP server share `tools.py`, so the same rules apply whether the caller is this app or another AI client.

## Author
Geetha Challa · [GitHub](https://github.com/gchalla2503)
