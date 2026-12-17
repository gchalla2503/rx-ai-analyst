"""Build a FAISS index from dbt manifest.json + catalog.json.

One document per model and per column: name, description, data type, tests, upstream refs.
TODO: implement with sentence-transformers (e.g. all-MiniLM-L6-v2) + faiss.IndexFlatIP.
"""
