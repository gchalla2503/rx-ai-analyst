"""Turn dbt artifacts (manifest.json + catalog.json) into compact table documentation.

The agent never sees the warehouse's full information_schema; it sees curated dbt
descriptions, column types, tests and lineage for the gold layer only.
"""
from __future__ import annotations

import json
from pathlib import Path


def build_metadata(manifest_path: Path, catalog_path: Path | None = None, schema: str = "gold") -> dict:
    manifest = json.loads(Path(manifest_path).read_text())
    catalog = json.loads(Path(catalog_path).read_text()) if catalog_path and Path(catalog_path).exists() else {}
    cat_nodes = catalog.get("nodes", {})
    nodes = manifest["nodes"]

    tests_by_model: dict[str, list[str]] = {}
    for node in nodes.values():
        if node.get("resource_type") != "test":
            continue
        meta = node.get("test_metadata") or {}
        label = meta.get("name", node["name"])
        col = node.get("column_name")
        for dep in node.get("depends_on", {}).get("nodes", []):
            tests_by_model.setdefault(dep, []).append(f"{label}({col})" if col else label)

    tables = []
    for uid, node in nodes.items():
        if node.get("resource_type") != "model" or node.get("schema", "").lower() != schema:
            continue
        cat_cols = {c.lower(): v for c, v in cat_nodes.get(uid, {}).get("columns", {}).items()}
        doc_cols = {c.lower(): v for c, v in node.get("columns", {}).items()}
        columns = []
        for name in list(cat_cols) or list(doc_cols):
            columns.append({
                "name": name,
                "type": cat_cols.get(name, {}).get("type", doc_cols.get(name, {}).get("data_type") or ""),
                "description": doc_cols.get(name, {}).get("description", ""),
            })
        tables.append({
            "name": node["name"],
            "schema": schema,
            "description": node.get("description", ""),
            "columns": columns,
            "upstream": [d.split(".")[-1] for d in node.get("depends_on", {}).get("nodes", [])],
            "tests": sorted(set(tests_by_model.get(uid, []))),
        })
    return {"tables": sorted(tables, key=lambda t: t["name"])}


def save_metadata(meta: dict, path: Path) -> None:
    Path(path).write_text(json.dumps(meta, indent=2))


def load_metadata(path: str | Path) -> dict:
    return json.loads(Path(path).read_text())


def table_doc_text(t: dict) -> str:
    """Text used for retrieval: names (split on underscores), descriptions and column info."""
    cols = " ".join(f"{c['name']} {c['name'].replace('_', ' ')} {c['description']}" for c in t["columns"])
    return f"{t['name']} {t['name'].replace('_', ' ')} {t['description']} {cols}"
