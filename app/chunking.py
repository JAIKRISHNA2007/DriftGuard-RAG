"""Document chunking using LangChain RecursiveCharacterTextSplitter."""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import CHUNK_OVERLAP, CHUNK_SIZE
from app.ingestion import infer_api_versions


def chunk_documents(
    documents: list[Document],
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[Document]:
    """Split documents into overlapping chunks while preserving and refining metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        add_start_index=True,
    )
    split_docs = splitter.split_documents(documents)

    enriched: list[Document] = []
    for idx, doc in enumerate(split_docs):
        meta = dict(doc.metadata)
        meta["chunk_id"] = f"c_{idx:04d}"
        meta["chunk_index"] = idx
        meta["char_length"] = len(doc.page_content)
        # Re-compute versions at chunk granularity for sharper version filtering
        meta["api_versions"] = infer_api_versions(doc.page_content)
        enriched.append(Document(page_content=doc.page_content, metadata=meta))
    return enriched
