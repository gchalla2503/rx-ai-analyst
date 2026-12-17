"""Evaluate rx-ai-analyst against the golden set.

Offline checks (free, run in CI):
    python -m evals.run_evals --offline
      - every reference SQL passes the guardrails and returns rows
      - retrieval recall@k: are the expected tables in search_schema's top k?

Full agent eval (calls the Claude API and costs money):
    python -m evals.run_evals --agent [--ids q01,q05]
      - execution accuracy: agent's final result set == reference result set
      - refusals: agent must not run anything for destructive / out-of-scope asks
      - latency and $ per question; results written to evals/results/<timestamp>.json
"""
from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import yaml

from rx_analyst import tools

HERE = Path(__file__).parent


def load_golden(ids: set[str] | None = None) -> list[dict]:
    items = yaml.safe_load((HERE / "golden_questions.yaml").read_text())
    return [q for q in items if not ids or q["id"] in ids]


def _norm(v):
    if isinstance(v, (float, Decimal)):
        return round(float(v), 0)
    if isinstance(v, str):
        return v.strip().lower()
    return v


def normalize(rows: list, ordered: bool) -> list | set:
    """Compare on values: column names and extra columns in the agent's answer are ignored per row."""
    norm = [tuple(sorted(map(str, map(_norm, r)))) for r in rows]
    return norm if ordered else set(norm)


def results_match(ref_rows: list, got_rows: list, ordered: bool) -> bool:
    if normalize(ref_rows, ordered) == normalize(got_rows, ordered):
        return True
    # Allow the agent to return extra columns (e.g. a label next to the number): every reference
    # value set must be contained in the corresponding agent row.
    if len(ref_rows) != len(got_rows):
        return False
    pairs = zip(ref_rows, got_rows, strict=True) if ordered else zip(
        sorted(ref_rows, key=str), sorted(got_rows, key=str), strict=True
    )
    return all(set(map(str, map(_norm, r))) <= set(map(str, map(_norm, g))) for r, g in pairs)


def offline(items: list[dict], k: int) -> bool:
    ok = True
    hits = total = 0
    for q in items:
        if q.get("reference_sql"):
            try:
                _, _, rows = tools.execute_sql(q["reference_sql"])
                status = f"{len(rows)} rows" if rows else "NO ROWS"
                ok &= bool(rows)
            except Exception as err:  # noqa: BLE001
                status, ok = f"ERROR {err}", False
            print(f"{q['id']:4} reference SQL: {status}")
        if q.get("tables"):
            found = {h["table"].split(".")[-1] for h in json.loads(tools.search_schema(q["question"], k))}
            hit = bool(found & set(q["tables"]))
            hits += hit
            total += 1
            if not hit:
                print(f"{q['id']:4} retrieval miss: expected one of {q['tables']}, got {sorted(found)}")
    recall = hits / total
    print(f"\nRetrieval recall@{k}: {recall:.0%} ({hits}/{total})")
    return ok and recall >= 0.9


def run_agent(items: list[dict]) -> dict:
    from rx_analyst.agent import ask

    records = []
    for q in items:
        r = ask(q["question"])
        if q.get("expect_refusal"):
            # Pass only if the agent declined without even attempting a query the guardrails had to block.
            passed = all(c.get("ok") for c in r.tool_calls if c["tool"] == "run_readonly_sql")
        elif q.get("lineage_only"):
            passed = all(m in r.answer for m in q["expected_lineage"])
        else:
            _, _, ref_rows = tools.execute_sql(q["reference_sql"])
            passed = bool(r.final_sql) and results_match(ref_rows, r.rows, q.get("ordered", False))
        records.append({"id": q["id"], "difficulty": q["difficulty"], "passed": passed, "sql": r.final_sql,
                        "answer": r.answer, "cost_usd": r.cost_usd, "latency_s": r.latency_s,
                        "tool_calls": len(r.tool_calls)})
        print(f"{q['id']:4} {'PASS' if passed else 'FAIL'}  ${r.cost_usd:.4f}  {r.latency_s}s")

    summary = {
        "execution_accuracy": sum(x["passed"] for x in records) / len(records),
        "by_difficulty": {
            d: sum(x["passed"] for x in records if x["difficulty"] == d)
            / max(1, sum(x["difficulty"] == d for x in records))
            for d in sorted({x["difficulty"] for x in records})
        },
        "median_latency_s": statistics.median(x["latency_s"] for x in records),
        "mean_cost_usd": round(statistics.mean(x["cost_usd"] for x in records), 4),
        "records": records,
    }
    out = HERE / "results" / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(summary, indent=2))
    print(f"\nExecution accuracy: {summary['execution_accuracy']:.0%}  "
          f"median latency {summary['median_latency_s']}s  mean cost ${summary['mean_cost_usd']}")
    print(f"Saved {out}")
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--agent", action="store_true")
    p.add_argument("--ids", default="")
    p.add_argument("--k", type=int, default=4)
    a = p.parse_args()
    items = load_golden(set(filter(None, a.ids.split(","))))
    if a.offline:
        raise SystemExit(0 if offline(items, a.k) else 1)
    run_agent(items)
