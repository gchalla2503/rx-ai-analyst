"""CLI: build metadata.json (the agent's schema knowledge) from dbt artifacts.

    python -m rx_analyst.index_metadata --target ../rx-lakehouse/dbt/rx_lakehouse/target --out demo/metadata.json
Run after `dbt docs generate` so catalog.json has column types.
"""
import argparse
from pathlib import Path

from .metadata import build_metadata, save_metadata

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--target", required=True, help="dbt target/ directory")
    p.add_argument("--out", default="demo/metadata.json")
    p.add_argument("--schema", default="gold")
    a = p.parse_args()
    t = Path(a.target)
    meta = build_metadata(t / "manifest.json", t / "catalog.json", schema=a.schema)
    save_metadata(meta, Path(a.out))
    print(f"{len(meta['tables'])} tables -> {a.out}")
