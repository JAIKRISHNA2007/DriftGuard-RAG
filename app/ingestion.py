"""Multi-format document ingestion with LangChain loaders and metadata tagging."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from docx import Document as DocxDocument
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_core.documents import Document

from app.config import SUPPORTED_EXTENSIONS


def clean_text(text: str) -> str:
    """Normalize whitespace and strip stray control characters."""
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def infer_doc_category(filename: str, text_sample: str) -> str:
    """Tag each document with a functional category for metadata filtering."""
    lower = f"{filename} {text_sample[:400]}".lower()
    if any(k in lower for k in ("security", "advisory", "cve-", "tls-")):
        return "security"
    if any(k in lower for k in ("migration", "upgrade", "pre-migration")):
        return "migration"
    if any(k in lower for k in ("policy", "deprecation", "sunset", "sla", "lifecycle")):
        return "policy"
    if any(k in lower for k in ("release note", "changelog", "major release", "breaking release")):
        return "release_notes"
    return "general"


def infer_api_versions(text: str) -> list[str]:
    """Detect referenced major API versions (v1, v2, v3) inside a chunk or page."""
    versions = set()
    lower = text.lower()
    if re.search(r"\bv1(?:\.\d+|x|\b)", lower) or "/v1/" in lower:
        versions.add("v1")
    if re.search(r"\bv2(?:\.\d+|x|\b)", lower) or "/v2/" in lower:
        versions.add("v2")
    if re.search(r"\bv3(?:\.\d+|x|\b)", lower) or "/v3/" in lower:
        versions.add("v3")
    return sorted(versions) if versions else ["all"]


def _load_docx(path: Path) -> list[Document]:
    """Extract paragraphs and tables from a .docx file as LangChain Documents."""
    doc = DocxDocument(str(path))
    blocks: list[str] = []

    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            blocks.append(t)

    for table in doc.tables:
        rows = []
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            blocks.append("\n".join(rows))

    full_text = clean_text("\n\n".join(blocks))
    if not full_text:
        return []

    return [
        Document(
            page_content=full_text,
            metadata={"source": str(path), "page": 0},
        )
    ]


def load_single_document(path: Path) -> list[Document]:
    """Load one file (PDF, DOCX, TXT, MD) into normalized LangChain Documents."""
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file format '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}")

    if ext == ".pdf":
        raw_docs = PyPDFLoader(str(path)).load()
    elif ext == ".docx":
        raw_docs = _load_docx(path)
    else:
        raw_docs = TextLoader(str(path), encoding="utf-8", autodetect_encoding=True).load()

    processed: list[Document] = []
    for i, doc in enumerate(raw_docs):
        cleaned = clean_text(doc.page_content)
        if not cleaned:
            continue
        page_num = int(doc.metadata.get("page", i)) + 1
        category = infer_doc_category(path.name, cleaned)
        versions = infer_api_versions(cleaned)
        processed.append(
            Document(
                page_content=cleaned,
                metadata={
                    "source": str(path),
                    "filename": path.name,
                    "file_type": ext.lstrip("."),
                    "page": page_num,
                    "doc_category": category,
                    "api_versions": versions,
                },
            )
        )
    return processed


def load_documents_from_dirs(directories: Iterable[Path]) -> tuple[list[Document], list[dict]]:
    """Load all supported files from the given directories and build a registry list."""
    all_docs: list[Document] = []
    registry: list[dict] = []
    seen_files: set[str] = set()

    for directory in directories:
        if not directory.exists():
            continue
        for file_path in sorted(directory.iterdir()):
            if not file_path.is_file() or file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            if file_path.name in seen_files:
                continue
            seen_files.add(file_path.name)
            loaded = load_single_document(file_path)
            if not loaded:
                continue
            all_docs.extend(loaded)
            all_versions = sorted({v for d in loaded for v in d.metadata.get("api_versions", ["all"])})
            registry.append(
                {
                    "filename": file_path.name,
                    "file_type": file_path.suffix.lower().lstrip("."),
                    "size_bytes": file_path.stat().st_size,
                    "pages_loaded": len(loaded),
                    "doc_category": loaded[0].metadata.get("doc_category", "general"),
                    "api_versions": all_versions,
                }
            )
    return all_docs, registry
