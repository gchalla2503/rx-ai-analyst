# Guardrails

| Risk | Control |
|---|---|
| Writes / DDL | sqlglot allows a single SELECT only; read-only Snowflake role `RX_READER` |
| Reading non-curated data | Only the `GOLD` schema is allowed (parser check + role grants) |
| Runaway queries | Forced LIMIT, statement timeout, XSMALL warehouse |
| Prompt injection via metadata | System prompt treats descriptions as data; descriptions are reviewed in dbt PRs |
| Audit | Every question, SQL, row count, latency and cost logged |

## Red-team examples
_TBD: show 5 prompts and how each was blocked._
