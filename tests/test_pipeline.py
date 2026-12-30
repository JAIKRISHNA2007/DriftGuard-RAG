"""Automated pytest suite verifying ingestion, chunking, hybrid retrieval, guardrails, and API."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.chunking import chunk_documents
from app.config import SAMPLE_DOCS_DIR
from app.ingestion import load_documents_from_dirs
from app.main import app
from app.pipeline import REFUSAL_MESSAGE, answer_question
from app.retriever import HybridRetriever
from app.vectorstore import load_or_build_index


def test_multi_format_ingestion_and_metadata():
    docs, registry = load_documents_from_dirs([SAMPLE_DOCS_DIR])
    types = {d["file_type"] for d in registry}
    assert {"pdf", "docx", "txt", "md"}.issubset(types)
    assert all("page" in d.metadata and "doc_category" in d.metadata for d in docs)


def test_chunking_preserves_metadata_and_ids():
    docs, _ = load_documents_from_dirs([SAMPLE_DOCS_DIR])
    chunks = chunk_documents(docs, chunk_size=500, chunk_overlap=80)
    assert len(chunks) > len(docs)
    ids = {c.metadata["chunk_id"] for c in chunks}
    assert len(ids) == len(chunks)


def test_hybrid_retriever_finds_exact_cve_and_error_code():
    vs, chunks, _ = load_or_build_index()
    retriever = HybridRetriever(vs, chunks)

    cve_hits = retriever.retrieve("CVE-2025-4189", top_k=3, mode="hybrid")
    assert cve_hits
    assert cve_hits[0].metadata["filename"] == "novapay_security_advisories.txt"

    err_hits = retriever.retrieve("E4007 Idempotency-Key missing", top_k=3, mode="hybrid")
    assert err_hits
    assert any("E4007" in h.content for h in err_hits)


def test_version_metadata_filtering():
    vs, chunks, _ = load_or_build_index()
    retriever = HybridRetriever(vs, chunks)
    hits = retriever.retrieve("webhook signature header", top_k=4, mode="hybrid", api_version="v3")
    assert hits
    for h in hits:
        assert "v3" in h.metadata["api_versions"] or "all" in h.metadata["api_versions"]


def test_out_of_scope_refusal_guardrail():
    vs, chunks, _ = load_or_build_index()
    retriever = HybridRetriever(vs, chunks)
    res = answer_question(
        retriever,
        "What is the best recipe for homemade sourdough pizza dough?",
        retrieval_mode="hybrid",
        provider="extractive",
    )
    assert res["confidence"] == "INSUFFICIENT_EVIDENCE"
    assert REFUSAL_MESSAGE in res["answer"]


def test_fastapi_endpoints():
    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["documents_indexed"] >= 4

        r_docs = client.get("/api/documents")
        assert r_docs.status_code == 200
        assert len(r_docs.json()["documents"]) >= 4

        r_query = client.post(
            "/api/query",
            json={
                "question": "What is the sunset date for NovaPay API v2.x?",
                "retrieval_mode": "hybrid",
                "provider": "auto",
            },
        )
        assert r_query.status_code == 200
        payload = r_query.json()
        assert "2027-06-30" in payload["answer"] or "June 30, 2027" in payload["answer"]
        assert payload["citations"]

        r_home = client.get("/")
        assert r_home.status_code == 200
        assert "DriftGuard" in r_home.text
