"""Schema retrieval: pick the gold tables most relevant to a question.

Default is a dependency-free BM25 ranker (fast, deterministic, good enough for a
dozen well-documented tables). `RX_RETRIEVER=embeddings` switches to FAISS +
sentence-transformers for larger schemas (install with `.[rag]`).
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .metadata import table_doc_text

_STOP = {"the", "a", "an", "of", "in", "by", "for", "and", "or", "to", "is", "what", "which", "how", "per",
         "with", "on", "at", "from", "show", "me", "top", "list", "are", "was", "were", "each"}


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP]


class BM25Retriever:
    def __init__(self, tables: list[dict], k1: float = 1.5, b: float = 0.75):
        self.tables = tables
        self.docs = [tokenize(table_doc_text(t)) for t in tables]
        self.k1, self.b = k1, b
        self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)
        df = Counter(term for d in self.docs for term in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.tf = [Counter(d) for d in self.docs]

    def search(self, query: str, k: int = 5) -> list[tuple[dict, float]]:
        q = tokenize(query)
        scores = []
        for i, tf in enumerate(self.tf):
            dl = len(self.docs[i])
            s = 0.0
            for term in q:
                if term in tf:
                    f = tf[term]
                    s += self.idf[term] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            scores.append((self.tables[i], s))
        return sorted(scores, key=lambda x: x[1], reverse=True)[:k]


class EmbeddingRetriever:
    def __init__(self, tables: list[dict], model_name: str = "all-MiniLM-L6-v2"):
        import faiss
        from sentence_transformers import SentenceTransformer

        self.tables = tables
        self.model = SentenceTransformer(model_name)
        vecs = self.model.encode([table_doc_text(t) for t in tables], normalize_embeddings=True)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(vecs)

    def search(self, query: str, k: int = 5) -> list[tuple[dict, float]]:
        q = self.model.encode([query], normalize_embeddings=True)
        scores, idx = self.index.search(q, min(k, len(self.tables)))
        return [(self.tables[i], float(s)) for i, s in zip(idx[0], scores[0], strict=True)]


def get_retriever(tables: list[dict], kind: str = "bm25"):
    return EmbeddingRetriever(tables) if kind == "embeddings" else BM25Retriever(tables)
