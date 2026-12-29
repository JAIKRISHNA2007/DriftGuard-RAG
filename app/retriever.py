"""Hybrid retriever combining FAISS semantic search and BM25 lexical search via RRF."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from app.config import RRF_K, TOP_K_BM25, TOP_K_FINAL, TOP_K_VECTOR


def _tokenize(text: str) -> list[str]:
    """Lowercase tokenizer preserving API identifiers like E4291, v3.2, and CVE-2025-4189."""
    return re.findall(r"[a-z0-9][a-z0-9_.\-/]*", text.lower())


def _matches_filters(
    doc: Document,
    api_version: str | None = None,
    doc_category: str | None = None,
) -> bool:
    if doc_category and doc_category != "all":
        if doc.metadata.get("doc_category") != doc_category:
            return False
    if api_version and api_version != "all":
        versions = doc.metadata.get("api_versions", ["all"])
        if api_version not in versions and "all" not in versions:
            return False
    return True


@dataclass
class RetrievedChunk:
    chunk_id: str
    content: str
    metadata: dict
    vector_score: float | None = None
    vector_rank: int | None = None
    bm25_score: float | None = None
    bm25_rank: int | None = None
    rrf_score: float = 0.0
    matched_by: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "filename": self.metadata.get("filename", "unknown"),
            "file_type": self.metadata.get("file_type", ""),
            "page": self.metadata.get("page", 1),
            "doc_category": self.metadata.get("doc_category", "general"),
            "api_versions": self.metadata.get("api_versions", ["all"]),
            "vector_score": round(self.vector_score, 4) if self.vector_score is not None else None,
            "vector_rank": self.vector_rank,
            "bm25_score": round(self.bm25_score, 4) if self.bm25_score is not None else None,
            "bm25_rank": self.bm25_rank,
            "rrf_score": round(self.rrf_score, 5),
            "matched_by": self.matched_by,
            "content": self.content,
        }


class HybridRetriever:
    """Fuses FAISS cosine similarity and BM25 keyword scores using Reciprocal Rank Fusion."""

    def __init__(self, vectorstore: FAISS, chunks: list[Document], rrf_k: int = RRF_K):
        self.vectorstore = vectorstore
        self.chunks = chunks
        self.rrf_k = rrf_k
        self._chunk_by_id: dict[str, Document] = {
            c.metadata["chunk_id"]: c for c in chunks
        }
        tokenized_corpus = [_tokenize(c.page_content) for c in chunks]
        self._bm25 = BM25Okapi(tokenized_corpus) if tokenized_corpus else None

    def retrieve(
        self,
        query: str,
        top_k: int = TOP_K_FINAL,
        mode: str = "hybrid",
        api_version: str | None = None,
        doc_category: str | None = None,
    ) -> list[RetrievedChunk]:
        """Run retrieval in 'hybrid', 'vector', or 'bm25' mode with optional metadata filters."""
        if not self.chunks:
            return []

        candidates: dict[str, RetrievedChunk] = {}

        # Fetch a wider pool before filtering so filtered queries keep recall
        pool_size = max(len(self.chunks), TOP_K_VECTOR * 3) if (api_version or doc_category) else max(TOP_K_VECTOR * 2, top_k * 2)
        pool_size = min(pool_size, len(self.chunks))

        # 1. Semantic Vector Search (FAISS L2 distance on normalized BGE embeddings -> cosine)
        if mode in ("hybrid", "vector"):
            vec_hits = self.vectorstore.similarity_search_with_score(query, k=pool_size)
            rank = 0
            for doc, l2_dist in vec_hits:
                if not _matches_filters(doc, api_version, doc_category):
                    continue
                rank += 1
                # For unit-normalized vectors: cos_sim = 1 - (l2_dist^2 / 2)
                cos_sim = max(0.0, min(1.0, 1.0 - (float(l2_dist) / 2.0)))
                cid = doc.metadata["chunk_id"]
                item = candidates.setdefault(
                    cid,
                    RetrievedChunk(chunk_id=cid, content=doc.page_content, metadata=doc.metadata),
                )
                item.vector_score = cos_sim
                item.vector_rank = rank
                item.matched_by.append("vector")
                if mode == "vector":
                    item.rrf_score = cos_sim
                else:
                    item.rrf_score += 1.0 / (self.rrf_k + rank)
                if rank >= max(TOP_K_VECTOR, top_k):
                    break

        # 2. Lexical BM25 Search (catches exact CVE IDs, error codes, header names)
        if mode in ("hybrid", "bm25") and self._bm25 is not None:
            q_tokens = _tokenize(query)
            if q_tokens:
                scores = self._bm25.get_scores(q_tokens)
                ranked_indices = sorted(
                    range(len(scores)),
                    key=lambda idx: float(scores[idx]),
                    reverse=True,
                )
                rank = 0
                for idx in ranked_indices:
                    score = float(scores[idx])
                    if score <= 0.0:
                        break
                    doc = self.chunks[idx]
                    if not _matches_filters(doc, api_version, doc_category):
                        continue
                    rank += 1
                    cid = doc.metadata["chunk_id"]
                    item = candidates.setdefault(
                        cid,
                        RetrievedChunk(chunk_id=cid, content=doc.page_content, metadata=doc.metadata),
                    )
                    item.bm25_score = score
                    item.bm25_rank = rank
                    item.matched_by.append("bm25")
                    if mode == "bm25":
                        item.rrf_score = score
                    else:
                        item.rrf_score += 1.0 / (self.rrf_k + rank)
                    if rank >= max(TOP_K_BM25, top_k):
                        break

        sorted_results = sorted(
            candidates.values(),
            key=lambda item: (item.rrf_score, item.vector_score or 0.0, item.bm25_score or 0.0),
            reverse=True,
        )
        return sorted_results[:top_k]

    def max_vector_score(self, query: str, api_version: str | None = None, doc_category: str | None = None) -> float:
        """Compute highest cosine similarity across candidate pool for grounding checks."""
        hits = self.retrieve(query, top_k=1, mode="vector", api_version=api_version, doc_category=doc_category)
        if not hits or hits[0].vector_score is None:
            return 0.0
        val = hits[0].vector_score
        return 0.0 if math.isnan(val) else val
