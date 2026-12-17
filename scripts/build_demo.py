"""Build the bundled demo warehouse and metadata from a local rx-lakehouse build.

Usage (after `make dbt-local` and `dbt docs generate --target duckdb` in rx-lakehouse):
    python scripts/build_demo.py --lakehouse ../rx-lakehouse
Copies only the GOLD schema into demo/rx_demo.duckdb and writes demo/metadata.json.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from rx_analyst.metadata import build_metadata, save_metadata

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--lakehouse", default="../rx-lakehouse")
    p.add_argument("--out", default="demo")
    a = p.parse_args()
    lake = Path(a.lakehouse)
    out = Path(a.out)
    out.mkdir(exist_ok=True)

    target = out / "rx_demo.duckdb"
    target.unlink(missing_ok=True)
    con = duckdb.connect(str(target))
    con.execute(f"ATTACH '{lake / 'rx_lakehouse.duckdb'}' AS src (READ_ONLY)")
    con.execute("CREATE SCHEMA gold")
    tables = con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_catalog = 'src' AND table_schema = 'gold'"
    ).fetchall()
    for (t,) in tables:
        con.execute(f"CREATE TABLE gold.{t} AS SELECT * FROM src.gold.{t}")
    con.execute("DETACH src")
    con.close()

    dbt_target = lake / "dbt" / "rx_lakehouse" / "target"
    meta = build_metadata(dbt_target / "manifest.json", dbt_target / "catalog.json", schema="gold")
    save_metadata(meta, out / "metadata.json")
    print(f"{len(tables)} gold tables -> {target}; {len(meta['tables'])} documented -> {out / 'metadata.json'}")
