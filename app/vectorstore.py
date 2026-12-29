"""Embedding generation (Hugging Face) and FAISS vector store management."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from app.chunking import chunk_documents
from app.config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    CHUNKS_CACHE_PATH,
    DOCS_REGISTRY_PATH,
    EMBEDDING_MODEL_NAME,
    FAISS_INDEX_PATH,
    INDEX_DIR,
    SAMPLE_DOCS_DIR,
    UPLOAD_DOCS_DIR,
)
from app.ingestion import load_documents_from_dirs


@lru_cache(maxsize=1)
def get_embedding_model(model_name: str = EMBEDDING_MODEL_NAME) -> HuggingFaceEmbeddings:
    """Load and cache the Hugging Face sentence-embedding model on CPU."""
    return HuggingFaceEmbeddings(
        model_name=model_name,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


def save_chunks_cache(chunks: list[Document], path: Path = CHUNKS_CACHE_PATH) -> None:
    payload = [
        {"page_content": c.page_content, "metadata": c.metadata}
        for c in chunks
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_chunks_cache(path: Path = CHUNKS_CACHE_PATH) -> list[Document]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Document(page_content=item["page_content"], metadata=item["metadata"]) for item in raw]


def load_documents_registry(path: Path = DOCS_REGISTRY_PATH) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def build_and_persist_index(
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> tuple[FAISS, list[Document], list[dict]]:
    """Ingest all sample + uploaded docs, chunk them, embed with HF, and save FAISS."""
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    raw_docs, registry = load_documents_from_dirs([SAMPLE_DOCS_DIR, UPLOAD_DOCS_DIR])
    if not raw_docs:
        raise ValueError("No supported documents found to index.")

    chunks = chunk_documents(raw_docs, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    embeddings = get_embedding_model()
    vectorstore = FAISS.from_documents(chunks, embeddings)

    vectorstore.save_local(str(FAISS_INDEX_PATH))
    save_chunks_cache(chunks, CHUNKS_CACHE_PATH)
    DOCS_REGISTRY_PATH.write_text(json.dumps(registry, indent=2), encoding="utf-8")

    return vectorstore, chunks, registry


def load_or_build_index() -> tuple[FAISS, list[Document], list[dict]]:
    """Load persisted FAISS index and chunk cache, or build them on first run."""
    if FAISS_INDEX_PATH.exists() and CHUNKS_CACHE_PATH.exists():
        embeddings = get_embedding_model()
        vectorstore = FAISS.load_local(
            str(FAISS_INDEX_PATH),
            embeddings,
            allow_dangerous_deserialization=True,
        )
        chunks = load_chunks_cache(CHUNKS_CACHE_PATH)
        registry = load_documents_registry(DOCS_REGISTRY_PATH)
        return vectorstore, chunks, registry
    return build_and_persist_index()
